# Handoff, part 5: bath counts, stale blog prices, style-frame posts (4–6 Nov 2026)

Updated: 2026-12-07 (style frames scheduled, Iguana Rock bath count fixed)

Nathanael's dad found wrong bathroom counts on the live site. This session fixed them, traced
why they happened, fixed the same error in other places it had spread to, and updated two
out-of-date blog posts. Near the end, another session asked it to turn six Saba "style frames"
into Instagram posts. They are built but **not scheduled**.

## Why the bath counts were wrong
The source spreadsheet (`R_E_V/Saba realty website/Website data.csv`) has a Bedrooms column
but **no Bathrooms column**. Commit `3bdf309` (1 Feb 2026) left all 11 homes with
baths == beds. Those numbers were later copied into descriptions, Instagram captions and
thumbnail images. Treat `bathrooms` in `data/listings.json` as unverified unless the broker
has confirmed it. This is also saved in auto-memory as `bathroom-counts-unverified.md`.

## Finished
- **Bath counts (sabanrealty PR #20, issue #19), live:** View Villa 3 → 4, Anslyn Estate
  4 → 2, House on the Path 2 → 1. The House on the Path description line and its generated page
  metadata were corrected too.
- **Blog (PR #24, issue #23), live:**
  - `blog/saba-property-prices`: land now starts at $106K and lists only current parcels.
    Commercial is now "from about $220K". House on the Path is "a five-minute hike from
    Windwardside". Dated November 2026.
  - `blog/where-to-live-on-saba`: the Zion's Hill land line reflects what is still available.
  - The blog card and sitemap `lastmod` dates are updated.
- **ig-auto (PR #60, issue #59):** the 6 Nov House on the Path post now says 2 bed / 1 bath.
  Its image is regenerated as `posts/house-on-the-path-v2.jpg` ("2BD | 1 BT"). The posted reel's
  record now matches the caption Nathanael corrected by hand on Instagram.
- **GitHub Pages outage, 4 Nov:** deploys sat queued with no runner for about 20 minutes while
  githubstatus.com said all was well. A cancel and a re-requested build through
  `gh api -X POST repos/nathanaelhub/sabanrealty/pages/builds` were followed by recovery; whether
  they caused it is unclear.

## Unfinished
1. **Six posted captions still have wrong bath counts.** Instagram's API can't edit captions,
   so they must be changed by hand in the app.
   - Anslyn, "4 bed / 4 bath" → "4 bed / 2 bath":
     - [featured](https://www.instagram.com/p/DagHuwGD_jf/)
     - [reel](https://www.instagram.com/reel/DalDFALEdbM/)
     - [voiceover reel](https://www.instagram.com/reel/DbTYyQlimFO/)
   - Anslyn [carousel](https://www.instagram.com/p/Dbvjd70EgWJ/): "Four bedrooms, four baths"
     → "Four bedrooms, two baths".
   - View Villa, 3 baths → 4:
     - [$980,000 View](https://www.instagram.com/p/Db3SgI6G782/)
     - [tour reel](https://www.instagram.com/reel/Db8b-WBDBpv/)

   - Iguana Rock, "2 bed / 2 bath" → "2 bed / 3 bath" (added 7 Dec): the 22 Jun featured post,
     the 17 Jul voiceover reel, the 22 Jul carousel and the 28 Sep "Still Turning Heads" post.

   All of the Anslyn and View Villa posts except the carousel also say "private viewing", which is banned; change it to
   "to book a viewing". The `schedule.json` records for these posts still hold the old text.
2. **Wrong counts printed on posted images:** Anslyn featured ("4BD | 4 BT") and the $980,000 View
   post ("3BD | 3BT"), plus Iguana Rock featured ("2 Bed · 2 Bath") and "Still Turning Heads"
   ("2BD | 2BT"). The only fix is to delete and repost. Nathanael hasn't decided.
3. **Questions for the broker:**
   - ~~Iguana Rock~~ **resolved 7 Dec:** Nathanael confirmed 3 baths. It was 3 / 3 before the
     1 Feb import (`3bdf309`) set it to 2 / 2. `data/listings.json` is fixed on branch
     `fix/iguana-rock-baths`. Posted captions and images are listed in items 1 and 2.
   - **Unconfirmed counts:** Troy Hill's half bath; View Villa's "three half baths"; the
     Statia Poolhouse (hidden, 5/5, but described as 9 bungalows); and the three rentals'
     bath counts, which nothing confirms.
4. **Style-frame posts: done.** Approved 12 Nov and merged in ig-auto PR #69 (issue #68) on
   2 Dec. Six photo posts run Mon 21 Dec, Mon 4, Wed 6, Fri 8, Wed 13 and Fri 15 Jan, with
   images on R2 at `posts/saba-frame-<name>.jpg`. The files and source are in
   `~/Desktop/Desktop/R_E_V/reelkit/reels/_saban/styleframes-ig/`. Frame 2 is judged to be
   Mt Scenery from the photo (no GPS data). **Mon 11 Jan is a reel placeholder with no video
   yet:** fill it with `/ig-fill-reel` once a reel is picked (suggested: Saba Stories, Captains
   & Lace). The cron skips it until then.
5. **Not this session's work:** `.gitignore` (motion-video ignores) and `videos/motion-2026-11/`
   (520 MB on disk) are uncommitted from the motion-videos session. They were left alone.
6. ~~Local `main` ahead/behind~~: level with origin as of 7 Dec.

## Next steps
1. ~~Style frames~~ done (item 4). Pick and finish a reel for the 11 Jan slot.
2. Ask the broker the questions in item 3, then update `data/listings.json` and any
   captions and images that use those counts.
3. Have Nathanael edit the six captions (item 1). Then copy the live captions into
   `ig-auto/schedule.json`.

## Commands
- Site tests: `bash scripts/site-test/run.sh` (add `static` for static checks only).
  `run.sh prod` waits for a Pages build of the **local** HEAD, so it never finishes while local
  `main` has unpushed commits. Check the live site with curl instead.
- Regenerate listing pages after editing a description: `python3 scripts/generate-listing-pages.py`.
  The generator copies each description into the page's metadata. The `site-conventions`
  skill says description edits don't need this, which is wrong; this is logged as task-observer
  observation 0108.
- Style frames: `cd ~/Desktop/reelkit/reels/_saban && python3 styleframes_ig.py && node shoot_ig.mjs`.
- Instagram thumbnails: `make_thumbnail.py` needs Pillow, which the system Python doesn't have.
  This session used a throwaway virtual environment.

## Outside the repo
- **sabanrealty `.env`:** `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_R2_ACCESS_KEY_ID`,
  `CLOUDFLARE_R2_SECRET_ACCESS_KEY`, `CLOUDFLARE_R2_BUCKET`.
- **ig-auto `.env`:** `IG_ACCESS_TOKEN`, `IG_USER_ID`, `IG_GRAPH_VERSION`, `R2_ACCESS_KEY_ID`,
  `R2_SECRET_ACCESS_KEY`, `R2_ACCOUNT_ID`, `R2_BUCKET`, `R2_PUBLIC_BASE`.
- **Files outside the repo:**
  - **On R2:** `posts/house-on-the-path-v2.jpg` (new). The old `posts/house-on-the-path.jpg`
    is still there.
  - **Auto-memory:** `bathroom-counts-unverified.md`.
  - **Task-observer log:** observations 0108 (the regeneration rule) and 0110 (the `prod` check).
