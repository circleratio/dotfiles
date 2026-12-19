#!/usr/bin/bash
# Remove ALL Docker containers, images and volumes on this host.
# Once every container is gone, all images and volumes count as unused,
# so named volumes (e.g. database data) are deleted too.
# Usage: docker-clear-all.sh [-y]   (-y: skip all confirmations)

set -u

usage() {
    echo "Usage: ${0##*/} [-y]" >&2
    exit 2
}

(( $# <= 1 )) || usage

yes=
case ${1-} in
    -y) yes=1 ;;
    '') ;;
    *) usage ;;
esac

if [[ -z $yes ]]; then
    read -r -p "Remove ALL containers, images and volumes (including named volumes / DB data) on this host? [y/N] " ans
    [[ $ans == [yY] ]] || { echo "Aborted."; exit 1; }
fi
force=${yes:+-f}

for f in compose.yaml compose.yml docker-compose.yaml docker-compose.yml; do
    if [[ -f $f ]]; then
        docker compose down
        break
    fi
done

# xargs -r: skip the command when there is nothing to remove.
docker ps -aq | xargs -r docker rm -f
docker image prune -a $force
docker volume ls -qf dangling=true | xargs -r docker volume rm
docker system prune --volumes $force

docker system df
