#!/usr/bin/env bash
# Renders every cinematic shot at 1080p/30 fps (resumable: existing frames are kept). Needs the stage
# preview on :4400 (see trailer/vite.config.ts). Usage: bash trailer/scripts/render-all-cinematics.sh [fps]
cd "$(dirname "$0")/../.."
FPS=${1:-30}
HANDLE=${HANDLE:-0.5} node trailer/scripts/capture-stage.cjs room,perch,andme,heroic,awkward,board,race,notes "$FPS" 1920 1080
HANDLE=${HANDLE:-0.5} node trailer/scripts/capture-stage.cjs early,ko,sheepish,perkup,pavilion,you,whatsay,finale "$FPS" 1920 1080
echo ALL-CINEMATICS-DONE
