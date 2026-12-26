# Stage 9 review: images

## State on 2026-12-26

**Every finding is fixed**, each with a test that failed first. The text below the table describes the code as it was reviewed.

| Finding | Fix | Test |
|---|---|---|
| 1 | `ImageTransport` gives Endpoint an empty body for any status but 200 (GAP-14) | `test_an_endless_failed_body_is_not_read` |
| 2 | Asks for `identity`, and refuses an answer that is compressed all the same | `test_a_compressed_image_is_refused_and_never_inflated` |
| 3 | An empty body raises `ImageError`, and an empty cached file is a miss | `test_an_empty_image_raises_and_is_not_cached` |
| 4 | A failed cache write is logged and the bytes are returned. `download` still raises for the caller's own file | `test_a_write_that_dies_leaves_no_cache_entry` |
| 5 | The name on disk is compared with the URL's before a read and before a replace. What differs is not cached | `test_names_windows_takes_for_one_are_two_images` |
| 6 | Only the standard port and no login, also on each redirect | `OTHER_ORIGINS` cases |
| 7 | The timeout covers the whole image | `test_the_timeout_covers_the_whole_image` |
| File locks | One lock around each look, read, replace and delete. A locked file is skipped by `prune` and is a miss to a read | `test_image_locks.py` |
| `transport=` | Reaches the images. The caller closes a transport given to `ImageClient` | `clients/test_client_images.py` |
| Closing between hops | `LibraryError`, and the next hop is not sent | `test_closing_between_two_hops_sends_no_more` |
| `prune` and junctions | Stays in its folder | `test_a_prune_does_not_leave_through_a_link` |
| Blocked event loop | File work runs in threads. The longest gap for 32 MiB fell from about 900 ms to 6 ms | `test_files_are_read_and_written_off_the_event_loop` |

Of the parts under "Not checked", cookies, netrc, cancellation, two closes, 150 downloads of one image and four processes on one folder have been run since. **Still not checked:** macOS (its file names may still clash by case), Linux, symlinks (only junctions), and a full disk. Two processes can still race on two names that differ only by case.

Guard removal: 124 changes, all noticed by a test. Three were not at first.

## The review

Opus review of a frozen copy, stopped early. Findings 1 to 7 were confirmed by running code on Python 3.14.7, Windows 11. No mutants ran, so the builder's claim of 30 caught removals is unchecked. Paths are under `scrydex-rewrite/src/scrydex/`, and line numbers may be off by one or two.

## Must fix

1. **The 32 MiB cap doesn't cover failed answers.** `images/session.py:94` (`fetch`); the cap is only in `read_image`, lines 152-160
   - A 200 MB body with a 404, or with a 302 that had no `Location`, was read in full each time, at a 400 MB memory peak. An endless body would never stop.
   - Endpoint reads a rejected stream to its end (`engine/attempts.py`, `yield reply.read`) before `read_image` runs.
   - Fix: an `on_response` hook that raises `ImageError` for any non-200 that won't be followed. Cover a 3xx with no `Location`, a bad one, or no redirects left.
2. **A small compressed body can exceed the cap in memory.** `images/session.py:153-154`
   - Gzip under 1 MB expanding to 300 MB was refused, but at a 301 MB peak: HTTPX inflates a whole network chunk before the length check.
   - Fix: send `Accept-Encoding: identity`, and refuse an answer that still has a `Content-Encoding`.
3. **An empty 200 is cached as the image.** `images/session.py:161`, `images/cache.py:126-133`
   - `Content-Length: 0` returned `b""` and left an empty file, which the default `ttl` serves forever. Same harm as SDK-29.
   - Fix: raise `ImageError` for an empty body, and treat a zero-byte cached file as a miss.
4. **Raw `OSError` reaches the caller after a successful download.** `images/client.py:86`, `images/url.py:62-74`
   - On Windows, names such as `a*b`, `a|b`, `NUL`, or a variant of 240 characters were requested once, then raised and lost the bytes.
   - Fix: in `get_bytes`, log a failed cache write and return the bytes. `download` should still raise if the caller's own file can't be written. This changes `test_a_write_that_dies_leaves_no_cache_entry`, which expects the error.

## Decide

5. **Different URLs share one cache entry.** `images/cache.py:108-124` (`path_for`)
   - Windows only, wrong image returned: `ME1-1` after `me1-1`, and the short name `LONGEX~1` after `longexpansion-1`. Whether real IDs differ only by case is unknown.
   - Any system, by design: `?v=2`, `#x`, `:8443`, `u:p@`. The current docs say the path alone is the key.
   - Fix: on a hit, compare the resolved path's real spelling with the URL's segments and treat a mismatch as a miss.

## Optional

6. **Any port on the image host is accepted.** `images/session.py:121-122` (`check_hop`), `images/url.py` (`check_url`). Require port `None` or 443.
7. **`timeout` doesn't limit a whole image.** With `timeout=0.5`, a body dripped over 3.3 s succeeded, but the config says "Seconds to wait for one image". Wrap the fetch in `asyncio.timeout`, or correct the wording.

## From reading only

- **Windows file locks, likely must-fix.** `path.unlink` in `prune_folder` (`cache.py:76, 86`) and `os.replace` in `write_atomic` should raise `PermissionError` if the file is open elsewhere. `prune` runs in a worker thread, so it can meet this client's own reads. Skip locked files, and treat an unreadable cached file as a miss.
- **`transport=` doesn't reach images.** `clients/base_client.py:107`. A test that passes a mock to `PokemonClient` and calls `images` would contact the real host. Pass it on, or say so in the docstring. If shared, both sessions would close it.
- Closing between redirect hops may give `ImageError` instead of `LibraryError`.
- `prune` through a junction might delete files outside the cache folder.
- Cache reads and writes block the event loop for up to 32 MiB, as in the current SDK.

## Differences from the current SDK missing from plan.md

- `:`, `\`, a trailing dot or space, and unprintable characters are refused on every system.
- `client.images` raises `LibraryError` if first used after `close`.
- Connection failures raise `ConnectionFailedError`, where the current SDK lets `httpx` errors through.
- A redirect off the host is refused (the SDK-11 fix).

## Confirmed sound

- Redirects to other hosts, `%2e` and `\@` forms, `ftp:`, `file:` and `data:` targets, and a loop.
- Short, cut, or badly compressed bodies raise `ConnectionFailedError` and leave no file.
- The connection pool was idle or empty after every completed run.

## Not checked

Cookies on a second request, cancellation part way, close during a download, two closes at once, 150 simultaneous downloads of one image, proxy variables and netrc, `LocalScrydex.images`, symlinks and junctions, a full disk or read-only folder, pruning during downloads, two processes on one cache, Unicode normalisation on macOS, and anything on Linux.

`probes-9/net.py` holds the parts that didn't run at its end, after two redirect cases that each wait 30 s. Both scripts take a copy's path and an existing temporary folder as arguments.
