# viola-accompanist

Experimental real-time score-following accompanist for viola. The core idea:
maintain an online, probabilistic mapping between real time and score time
(tempo tracking), and drive the accompaniment from that belief — rather than
offline DTW alignment.

## Layout

- `follower/` — Python core: `sense.py` (audio features), `believe.py`
  (probabilistic score follower), `accompany.py`, `score.py`, `synth.py`
- `step1_make_testdata.py` … `step5_playalong.py` — incremental experiment
  scripts, from synthetic test data to an audible play-along loop
- `web/` — browser prototype (JS/Web Audio port with a demo mode)

## Status

Work in progress / research code. See `PROGRESS.md` for the current state and
`CLAUDE.md` for the architecture principles.
