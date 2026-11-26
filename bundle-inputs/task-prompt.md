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

## Prompt correction (2026-11-26 ~01:30 KST, bundle blocker fix)

The first bundle attempt FAILED (exit 2): the parent session
b5a1b94c opens with an empty-text file upload, so no chain reached a
session holding the prompt. Root cause found in cli/makefun.mjs:
the record's prompt must be the PERSON's own words, word for word,
and the chain must reach a session holding it (opensWithPrompt or a
later person message, exact normalized match). The hand-off brief
text was never typed by the person, so no chain could ever hold it.

The person's actual words for this run: "만들자", typed in the main
chat 2026-11-26T00:31:16Z (session 1de10b8f-1185-4ebf-8021-73ffc068891b),
approving the build after the parent presented the bounty.
prompt.txt now holds exactly that (9 bytes, byte-verified against the
main-chat session file). --prompt-origin handed-off, --prompt-via
"hand-off from the parent agent; the person typed this in the main chat".
Parent chain (nearest first): b5a1b94c (side chat, depth 1),
1de10b8f (main chat, depth 2, holds "만들자"). The main-chat session
is 75,622,410 bytes — under the 128 MiB per-context-session cap, and
the two parents together are under the 256 MiB total cap — so the
bundle carries the full main-chat session (redacted by --redact).
That is what the kit's chain rule requires; there is no smaller
session holding the prompt.
