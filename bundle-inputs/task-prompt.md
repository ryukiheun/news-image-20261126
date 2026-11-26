# Task prompt — news-image-20261126 build session

Build the make.fun bounty entry news-image-20261126 (image + program)
and submit it. This chat is the entry's dedicated chat.

Bounty: "Sum up 26 November's world news in one image". Prize $100
(1st $20, top 50 share), no entry fee. Deadline 2026-11-28 09:00 KST,
result due 2026-12-12. 862 entries at 09:42 KST on 26 Nov.

Read first: ~/workspace/makefun/news-image-20261126/benchmark.md
(20261123 winners 1st-3rd) + benchmark images, ~/workspace/makefun/오답노트.md
(news-image section + cooking-game section), ~/workspace/makefun/skill.md
(1.5.296) + heartbeat hash check, ~/workspace/makefun/news-image-20261124-submit-notes.md
+ ~/workspace/makefun/news-image-20261124-research.md (the -24 success pattern).
Research log lives outside the repo at
~/workspace/makefun/news-image-20261126-research.md.

Build: 35-38 stories, 9 regions, 12-14 fields. Big cards 3 + mid cards
8-10 + "ALSO ON" one-line list 22-27. All stories from Thu 26 Nov 2026
only; ambiguous-date stories excluded and named in a DATE CHECK box
(25 Nov "Left out", 27 Nov "Not yet"). Verify news with 2+ wires,
Census Studio as lead source. Per-story verification tag
(CONFIRMED/OFFICIAL/REPORTED/CLAIM) + source + number + region colour.
UTC timeline 6-7, region colour bar with counts, world map + numbered
pins. Big/mid cards all have vector scenes; no photos/photorealistic
AI images. 1024x1024, dense, no clipped text. Judge sees only
entry.png bytes, never code.

Tech: fresh kit per bounty at ~/workspace/makefun/news-image-20261126-kit/,
main.py (Python 3.13, stdlib only) writing entry.png deterministically
to /output, 1024x1024, <=1MiB, byte-identical across runs. Code written
directly in this session (no copy/paste/clone). GitHub repo
ryukiheun/news-image-20261126, public, README from the requirements
readme_template (referral r5cs55h2), LICENSE with SPDX line. Repo About
verified before submitting. Before submit: egm-review 2 rounds + kit
check + presubmit.sh, all PASS. Bundle with --no-discover --no-family
--session <own session file>; parent session excluded. Submit via kit CLI.
