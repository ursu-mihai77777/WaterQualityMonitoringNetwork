#!/bin/sh
set -e
cd /certs
if [ -f ca.crt ] && [ -f server.crt ] && [ -f server.key ]; then
  echo "certificatele exista deja in certs/"
  exit 0
fi
apk add --no-cache openssl >/dev/null

SAN="DNS:mosquitto,DNS:localhost,IP:127.0.0.1"
if [ -n "$CERT_EXTRA_SAN" ]; then
  SAN="$SAN,$CERT_EXTRA_SAN"
fi

cat > ca.cnf <<CNF
[req]
distinguished_name = dn
x509_extensions = v3_ca
prompt = no
[dn]
CN = WaterQuality Local CA
[v3_ca]
basicConstraints = critical, CA:TRUE
keyUsage = critical, keyCertSign, cRLSign
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
CNF

cat > server.ext <<CNF
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = $SAN
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid, issuer
CNF

openssl req -x509 -new -nodes -newkey rsa:2048 -sha256 -days 825 -config ca.cnf -keyout ca.key -out ca.crt
openssl req -new -nodes -newkey rsa:2048 -sha256 -subj "/CN=mosquitto" -keyout server.key -out server.csr
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 825 -sha256 -extfile server.ext -out server.crt
rm -f server.csr server.ext ca.cnf ca.srl

chmod 600 ca.key
chmod 644 ca.crt server.crt
chown 1883:1883 server.key
chmod 640 server.key
echo "certificate generate in certs/:"
openssl x509 -in server.crt -noout -subject -ext subjectAltName
