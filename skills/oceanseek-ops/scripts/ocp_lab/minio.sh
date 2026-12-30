# Pinned amd64 binary layer of quay.io/oceanbase/minio RELEASE.2025-10-15T17-29-55Z.
set -euo pipefail
umask 077
mkdir /data/1/minio
cd ~/ocp-test
digest=549924c620ae1c6822e9b3541ec0261bec9f87fc214d6ca2b00f12dddc33697f
# A single long-lived Quay connection can stall. Fetch bounded ranges and
# verify the complete pinned layer before extracting either executable.
/usr/libexec/platform-python - "$digest" <<'FETCH'
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from registry import segment
import shutil
import sys

url = "https://quay.io/v2/oceanbase/minio/blobs/sha256:" + sys.argv[1]
size, block = 141496320, 2 * 1024 * 1024
layer = Path("minio.tar")
with ThreadPoolExecutor(max_workers=16) as pool:
    jobs = [pool.submit(segment, url, layer, start, min(size, start + block), size)
            for start in range(0, size, block)]
    with layer.open("xb") as out:
        for job in jobs:
            part = job.result()
            with part.open("rb") as src:
                shutil.copyfileobj(src, out, 1024 * 1024)
            part.unlink()
FETCH
echo "$digest  minio.tar" | sha256sum -c -
tar xf minio.tar usr/bin/minio usr/bin/mc
printf 'MINIO_ROOT_USER=%s\nMINIO_ROOT_PASSWORD=%s\n' "$(openssl rand -hex 10)" "$(openssl rand -hex 20)" >minio.env
set -a
source minio.env
set +a
nohup ./usr/bin/minio server --address "$1:9000" --console-address 127.0.0.1:9901 /data/1/minio >minio.log 2>&1 </dev/null &
pid=$!
for i in $(seq 1 60); do
    kill -0 "$pid"
    if curl -fs --noproxy '*' "http://$1:9000/minio/health/ready"; then
        export MC_HOST_lab="http://$MINIO_ROOT_USER:$MINIO_ROOT_PASSWORD@$1:9000"
        ./usr/bin/mc mb lab/skill-ocp-log lab/skill-ocp-data
        exit 0
    fi
    sleep 1
done
exit 1
