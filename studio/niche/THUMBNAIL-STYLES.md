# 🖼️ Thumbnail Styles

`thumbnail.py` ke 8 styles (competitors se seekhe). Har video par style badlo.

| style | look | default vibe | kab |
|---|---|---|---|
| `ko` | girne wala lamha + bara lafz + laal glow | brutal | KO video |
| `hero` | fighter ek taraf, 1-2 lafz doosri taraf | brutal | profile / power video |
| `bigword` | poora frame + ek bohat bara lafz | dark | "DESTROYED" story |
| `faceoff` | do fighters + VS | brutal | A vs B |
| `bar` | neeche laal patti | brutal | series |
| `arrow` | laal teer + gola | hype | "ye dekho" lamha |
| `sticker` | tirchi parchi + line | hype | compilation / Shorts |
| `caption` | chehra + chhoti box line (VoteSport jaisa) | story | kahani video |

```bash
python3 studio/tools/thumbnail.py --list
python3 studio/tools/thumbnail.py --project <p> --style ko --frame "raw.mp4:681" --text "*20* YEARS|OLD"
python3 studio/tools/thumbnail.py --project <p> --style faceoff --left "raw.mp4:609" --right "raw.mp4:428" --text "TYSON|BERBICK"
```
`*lafz*` = rang wala. `--vibe legend` = alag font + rang. Purani 4:3 footage kaati nahi jaati (sar bachta hai).

## Qaide
- Frame `sheet.py` se chuno — chehra saaf + sharp.
- Chehra kabhi na kate, lafz chehre par nahi. 2-4 lafz kaafi.
- Record/naam sirf on-screen graphic se (pakka), andaza nahi.
- Zyada dramatic chahiye to dono fighters ke face crops + apna AI tool (prompt khud do).
