# HUNT-002

- Status: complete
- Scope: `endpoint/src/endpoint`
- Commit: 6d97b68b0d02
- Approved: 2026-12-24
- Focus: problems left over from the fixes of hunt 001
- Combined run: in groups only, on both Pythons: each area's fixes together, then most of the later source fixes together. All pass but one test case, which messages.origins-02 changes on purpose. All findings at once was not run

Historical run. See ../open.md and ../closed.md for current counts.

## Baseline

Every command runs against a copy. `COPY` stands for that copy's root. The last
row names what this machine cannot test.

| Check | Command | Result |
|---|---|---|
| Environment | `py -3.12 -m venv ENV`, then `ENV/Scripts/python -m pip install httpx2==2.18.1 pydantic==2.14.4 msgspec==0.23.0 pytest pytest-xdist hypothesis ruff mypy pyright`. Again with `py -3.14`. Do not install `endpoint` itself: an editable install tests the wrong copy | Python 3.12 and 3.14 |
| Tests, Python 3.14 | `cd COPY/endpoint`, then `python -m pytest -q -p no:cacheprovider -n 4` | 3031 passed, 1 skipped, 8 xfailed, about 30 s |
| Tests, Python 3.12 | The same | 3023 passed, 9 skipped, 8 xfailed |
| Lint | `cd COPY/endpoint`, then `python -m ruff check src tests examples scripts` | clean |
| Types | `cd COPY/endpoint`, then `python -m mypy` | clean, 231 files |
| Types | `cd COPY/endpoint`, then `python -m pyright --pythonpath ENV/Scripts/python` | 0 errors, 0 warnings |
| Docstrings | `python -I .agents/skills/python-coding/scripts/lint_docs.py COPY/endpoint/src` | 0 errors, 3 review items |
| Not tested here | none | Linux; Expat older than 2.4.1; Tomcat and IIS; HTTP/2 beyond the transport tests |

## Areas

One hunter, one verifier and, later, one fixer model for each area. `bug-fix`
fills in **Fixer**.

| # | Area | Modules | Depth | Hunter | Verifier | Fixer |
|---|---|---|---|---|---|---|
| 1 | adapters-structure | `adapters.structure` | deep | opus | opus | none |
| 2 | messages-address | `messages.addresses`, `messages.method`, `messages.options`, `messages.origins`, `messages.segments` | deep | opus | opus | none |
| 3 | engine-flow | `engine.exchange`, `engine.hops` | deep | opus | opus | none |
| 4 | transports-messages | `transports.httpx_messages` | deep | opus | opus | none |
| 5 | adapters-types | `adapters.fields`, `adapters.generics` | deep | opus | opus | none |
| 6 | adapters-libraries | `adapters.msgspec`, `adapters.pydantic`, `adapters.registry`, `adapters.stdlib` | deep | opus | opus | none |
| 7 | operations | `operations.arguments`, `operations.base`, `operations.pages`, `operations.blocking`, `pagination.walk`, `retry.policy` | standard | sonnet | sonnet | none |
| 8 | binding | `binding.generics`, `binding.hints`, `binding.plan`, `components.base`, `mounts.declared`, `params.base`, `params.query` | standard | sonnet | sonnet | none |
| 9 | engine-messages | `engine.parts`, `engine.requests`, `codecs.form_codec`, `codecs.xml_builder`, `codecs.xml_codec`, `messages.async_stream`, `messages.lines`, `messages.query`, `messages.response`, `messages.stream`, `messages.text` | deep | opus | opus | none |
| 10 | clients-transports | `auth.api_key`, `auth.renewable`, `cache.sqlite`, `clients.base`, `clients.checks`, `transports.checks`, `transports.httpx`, `transports.sent_cookies` | deep | opus | opus | none |
| 11 | testing-errors-twin | `errors.configuration`, `errors.request`, `testing.manifest`, `testing.sendable`, `testing.sent_headers`, `testing.transport`, `twin` | standard | sonnet | sonnet | none |

| Modules | Reason |
|---|---|
| `__init__`, `adapters`, `auth`, `binding`, `cache`, `clients`, `codecs`, `components`, `engine`, `errors`, `messages`, `mounts`, `operations`, `pagination`, `params`, `py.typed`, `ratelimit`, `retry`, `testing`, `transports` | No problem was left over in the other modules of these packages |

## Lanes

Resumed 2026-12-24 at owner request with 50 selected issues. The selection is
fixed and stays the same on resume. The owner approved the fixer models. A
fresh Opus checker takes each batch. A failed check goes to an Opus repair.

1. `ep17/adapters`, existing candidates: CONTRACT-0063, CONTRACT-0064, BUG-0134, BUG-0135
2. `ep17/binding`, existing candidates: BUG-0139, BUG-0140, BUG-0141, BUG-0142
3. `ep17/twins`, existing candidates: DOCS-0006, DOCS-0008, BUG-0165, BUG-0166, BUG-0167, BUG-0168
4. Opus, after 1: BUG-0136, BUG-0137, BUG-0177, CONTRACT-0065, CONTRACT-0066
5. Sonnet, after 1: BUG-0173, BUG-0174, BUG-0176, BUG-0180, TEST-0112
6. Opus, after 2: CONTRACT-0068, CONTRACT-0069, CONTRACT-0070, CONTRACT-0076
7. Sonnet, after 3: BUG-0169, BUG-0179
8. Opus: BUG-0143, BUG-0144, BUG-0145, BUG-0146, BUG-0147, BUG-0148, BUG-0151, BUG-0181
9. Sonnet, after 8: BUG-0157, BUG-0158, BUG-0163, BUG-0164, CONTRACT-0071, CONTRACT-0072, CONTRACT-0074, DOCS-0002
10. Sonnet, after 9: DOCS-0007, SECURITY-0011, TEST-0111
11. Sonnet: CONTRACT-0079

Left out: BUG-0170 (deferred) and CONTRACT-0009 (blocked).

Batch 8, `ep17/requests` at 8d473ddaf2628217590ed2945cfcad54f5da2e6c, passed its check and was integrated at 102ac064b9e0dade4c06634094f4456d9d74f16a. BUG-0181 closed with it. 3594 passed on 3.12.10 and 3608 on 3.14.3.

Batch 3, `ep17/twins`: DOCS-0006, DOCS-0008, BUG-0165, BUG-0166 and BUG-0167 passed and were integrated at 32e5844b366cda5590ac95569b32a02d1a2980f1, up to 54a0a0f on that branch. BUG-0168 is held: 9b23b10 and 62334aa stay on the branch, unmerged, until the owner answers its new question. BUG-0169 and BUG-0179 (batch 7) wait for it. Integrated baseline: 3631 passed, 15 skipped, 2 xfailed on 3.12.10; 3645 passed, 1 skipped, 2 xfailed on 3.14.3.

Batch 11, `ep17/sessions`, passed its check and was integrated at db1bc8d34bf5c0b04dd4404df0e9185ac3bf2530. Integrated baseline: 3641 passed, 15 skipped, 2 xfailed on 3.12.10; 3655 passed, 1 skipped, 2 xfailed on 3.14.3.

Batch 2, `ep17/binding` at 953c91e, passed its checks and was integrated at 23d888e4fd1f76e11a092905752aba64bb04d361. BUG-0142 needed three repairs; only the last, 8e92b44 with tests in 953c91e, passed. Integrated baseline: 3707 passed, 22 skipped, 2 xfailed on 3.12.10; 3728 passed, 1 skipped, 2 xfailed on 3.14.3.

Batch 1, `ep17/adapters`: CONTRACT-0063, CONTRACT-0064 and BUG-0134 passed and were integrated at f086894a4fc025ee464985b085a3e11b822cfc4c, without BUG-0135. Their evidence and the checker's probes print the same with and without it on three environments. BUG-0135 is held: 037555d, e16fda2 and 109878d failed and stay on the branch, unmerged, until the owner answers its new question. Integrated baseline: 3729 passed, 22 skipped, 2 xfailed on 3.12.10; 3750 passed, 1 skipped, 2 xfailed on 3.14.3.

Batch 5, `ep17/codecs`, passed its check and was integrated at 9da0174057463f5985ee874601da9d99922cdbb1. Integrated baseline: 3742 passed, 22 skipped, 2 xfailed on 3.12.10; 3763 passed, 1 skipped, 2 xfailed on 3.14.3.

Batch 6, `ep17/generics`, passed its checks and was integrated at 2099786536831f4ac992154c0813c13598f53e7d. CONTRACT-0069 failed its first check and passed after a correction, with a second fresh checker. Integrated baseline: 3830 passed, 22 skipped, 2 xfailed on 3.12.10; 3851 passed, 1 skipped, 2 xfailed on 3.14.3.

Batch 4, `ep17/structure`, passed its check and was integrated at f8fc98182fefb1b57df69f0ab249991155ee053d. The two expected failures of the baseline are now ordinary tests. Integrated baseline: 3869 passed, 22 skipped on 3.12.10; 3890 passed, 1 skipped on 3.14.3.

Batch 9, `ep17/limits`, passed its checks and was integrated at 23987ad0d6e5d9353b1373006a40513c0f72a40e. BUG-0163, CONTRACT-0074 and DOCS-0002 failed a first check and passed after a correction, each with a fresh checker. Integrated baseline: 3954 passed, 22 skipped on 3.12.10; 3975 passed, 1 skipped on 3.14.3.

Batch 10, `ep17/addresses`, passed its check and was integrated at a591f8908b52b757be12e780c4bf91e14e37c29a. The coordinator then limited the same promise in the errors guide, the changelog and the RequestValidationError docstring, as the checker suggested. Integrated baseline: 3986 passed, 22 skipped on 3.12.10; 4007 passed, 1 skipped on 3.14.3.

Batch 7, `ep17/converter`, passed its checks and was integrated at 4c0bdc844042c4fadfbc625499ee6bf99ebb7047. BUG-0169 failed its first check and passed after a correction, with a second fresh checker. Every batch is now integrated. BUG-0135 and BUG-0168 are blocked on the owner, each with its question in its report; their candidates stay unmerged on `ep17/adapters` and `ep17/twins`. Integrated baseline: 4013 passed, 22 skipped on 3.12.10; 4034 passed, 1 skipped on 3.14.3.

BUG-0168, `ep17/builtins`, was rebuilt by the owner's option (a), passed its checks and was integrated at 7b9c8846958c87cf9b513a7452502a61be680780. The older candidates on `ep17/twins` stay unmerged. Integrated baseline: 4107 passed, 22 skipped on 3.12.10; 4128 passed, 1 skipped on 3.14.3.

BUG-0135, `ep17/dataclasses`, was rebuilt by the owner's option (a), passed its checks and was integrated at ae3c89698409699f378c43caaf8c78bf4989d317. All 50 selected issues are now closed. The older candidates on `ep17/adapters` stay unmerged. Integrated baseline: 4202 passed, 22 skipped on 3.12.10; 4223 passed, 1 skipped on 3.14.3.

### Earlier recovery

Recovery from main `52ba9962a60301f71a6c8b20aae68b68b78fdd90` on 2026-12-24.
The owner delegated model choice and authorized a fresh CONTRACT-0064 repair.
The initial selection below is fixed. The original branch and candidates stay
in the table for provenance. Each batch uses a separate worktree and a fresh
GPT-6.3 Astra checker with high reasoning.

- `ep17/reliability` covers SECURITY-0008, CONTRACT-0073, DOCS-0005.
- `ep17/adapters` covers CONTRACT-0063, CONTRACT-0064, BUG-0134, BUG-0135.
- `ep17/binding` covers BUG-0139, BUG-0140, BUG-0141, BUG-0142.
- `ep17/twins` covers DOCS-0006, BUG-0165, BUG-0166, DOCS-0008, BUG-0167, BUG-0168.

The coordinator recovered reliability and binding. GPT-6.3 Astra with high
reasoning handles the adapter and twin repairs. Each report lists patch files.
Python 3.12.10 passed 3461 tests with 15 skips and Python 3.14.3 passed 3475
with one skip. Both had two expected failures and caught the isolated source
failure. Ruff, mypy and Pyright were clean. Docstrings had three review items.

Batch ep17/reliability at ef0521e0fbc489b97c8d2eea609b653e0ed8e268. Integrated baseline on Python 3.12.10 (3470 passed, 15 skipped, 2 xfailed) and 3.14.3 (3484 passed, 1 skipped, 2 xfailed). Ruff, mypy and Pyright clean. Docstrings had three existing review items. This first successful integration satisfies the issue registry upgrade phase 5 exit check.

| ID | Branch | Candidates | Last check | Next action |
|---|---|---|---|---|
| SECURITY-0008 | endpoint-002/transports.log_filter-01 | 258e49bff1bbdc84975b2fb024b2754cce075cbc | independently verified and integrated after partial check | complete in 1598880b227665c04d48467755c0a3c2275145df |
| CONTRACT-0063 | endpoint-002/adapters.registry-01 | 402abae8e6616d0e6d967f5f990c2ad9a836bb7e | independently verified and integrated | complete in bcc0e05c62af8244cfb7f892d25e43b891ed47d9 |
| CONTRACT-0064 | endpoint-002/adapters.structure-01 | 09a7cc9e1b5ad0652e459a43ed2d1197ff7f9496 d1083c54f609cf596b75a0e412f26bad26150cb6 | independently verified and integrated | complete in 9c75bc1e86cde5a9c42ad3075c819110d07c08f7 20fb39f722e703e191902de360fa92e330d86b0c |
| BUG-0134 | endpoint-002/adapters.registry-01 | 117206da27cf64ba9eed1f72b776badf42bd6eaf | independently verified and integrated | complete in ea38289c5a25d1e87d8a9ba3e23b5b1612041c70 |
| BUG-0135 | endpoint-002/adapters.registry-01 | be735a1a53170a2ad96cecfff82948de9d817deb | independently verified and integrated | complete in bd7ecc017fcc4259a7732d055247a1c82a24fba0 c7bb660d7e4b5c136ac4c3c362d3dbc6f5f441bd 4cc864a2374e448c2b8d12a5e905df65fbbb3a83 |
| CONTRACT-0065 | - | - | independently verified and integrated | complete in 7689c395b33176664565c42d911535bede3f5aa9 |
| BUG-0136 | - | - | independently verified and integrated | complete in acb4e6374f651bb6c82a622b84fee8e32328b756 |
| CONTRACT-0066 | - | - | independently verified and integrated | complete in 9600086f8c330190361180ee6fd73db5b926a5a4 |
| BUG-0137 | - | - | independently verified and integrated | complete in 89ab090a6510782627a834b16a8ff3a3b46c8218 |
| BUG-0139 | endpoint-002/binding.generics-01 | 7cb5f0727dfb08cf4c3b56534d431db6b110e1af | independently verified and integrated | complete in b978034eb185fbbb1a8564ce2f80eeccdbbe236a |
| CONTRACT-0068 | - | - | independently verified and integrated | complete in d334ff8b2324f14d1442df2a15c12171c752427e |
| CONTRACT-0069 | - | - | independently verified and integrated | complete in 0588c393bf4a05f8850bd1640d9ff18572ec522a 07e5f67561af1410c7f8e726ceef1186262918c2 |
| BUG-0140 | endpoint-002/transports.log_filter-01 | 702dca5936f436599ce630d5763dca51b8e2b0d5 | independently verified and integrated | complete in 68862787b97843f13a5213d5a3a910e23ba46a1f |
| BUG-0141 | endpoint-002/transports.log_filter-01 | 18ea1da01bfed9b7b9225464fdf35f2dd26ccb50 b60a18b86cfcbb7414d0a5444ad85a26b6d5d961 | independently verified and integrated | complete in 0f101e57876df9004c8c92110127e3545b3a2d88 |
| BUG-0142 | endpoint-002/transports.log_filter-01 | e606be59cf3f7cbcc796056d261831f8fd4804d5 | independently verified and integrated | complete in c324de08e9bb6174fd4a1acf9c4baef82695cf48 a3b00e5cb25fe8779a20810a6d608ed2cdf44956 8e92b44f68124a9d018d87e968a5cadce4b5708d 953c91e8b8790741928deb3ccfe117520e629594 |
| CONTRACT-0070 | - | - | independently verified and integrated | complete in d468624687a790b7457b9d1b387ddf1bcf8f538a |
| DOCS-0002 | - | - | independently verified and integrated | complete in 419574689d0c69352248f536a8d15d86b641416d c900bea399e882eb7975273b115afd47494bc44b |
| CONTRACT-0071 | - | - | independently verified and integrated | complete in 54b100977c8b2a441f2415d76b3dbf9f10a94db7 |
| BUG-0143 | - | - | independently verified and integrated | complete in 2839087399ee9a7490bfb24b037a40a9c3c21b49 |
| BUG-0144 | - | - | independently verified and integrated | complete in 0d1d747d843717e3460cfead8d63b80c38002e92 |
| BUG-0145 | - | - | independently verified and integrated | complete in c23c2b779bf72884461138ef7d4e21da1865bafb |
| BUG-0146 | - | - | independently verified and integrated | complete in 3230fe4708edf930e0bd4e8543bd77791575accd |
| CONTRACT-0072 | - | - | independently verified and integrated | complete in 570d3e9096850962407838a2b30ef6ba7acc2406 |
| BUG-0147 | - | - | independently verified and integrated | complete in 3fd0e19bf43f574217c763ba097140c39e3c9745 102ac064b9e0dade4c06634094f4456d9d74f16a |
| BUG-0148 | - | - | independently verified and integrated | complete in 1e02c7fb5bada9ee1dbe07396ac315202b02bebf 102ac064b9e0dade4c06634094f4456d9d74f16a |
| SECURITY-0011 | - | - | independently verified and integrated | complete in 6dba355d3176a400f09a4bb43a6b208453c0a574 |
| CONTRACT-0073 | endpoint-002/transports.log_filter-01 | a691328e34636c49e21f680878723acd439c0fe3 | independently verified and integrated after partial check | complete in ed06f64b14ee4145a788eb851d49fdf8ff2172eb |
| BUG-0151 | - | - | independently verified and integrated | complete in 8d473ddaf2628217590ed2945cfcad54f5da2e6c |
| CONTRACT-0074 | - | - | independently verified and integrated | complete in 8ba910b45ccd5a6b8949a61f2d6c9cc60cc77d35 eff1bc1b3c7924c8001586f463a6bfa3a85350bc |
| CONTRACT-0076 | - | - | independently verified and integrated | complete in 278f50dccfb25191f990716301b2396a74531ff1 |
| DOCS-0005 | endpoint-002/transports.log_filter-01 | 93790b3873b87b394440b6cafebfa19d30faa0f9 | independently verified and integrated after partial check | complete in ef0521e0fbc489b97c8d2eea609b653e0ed8e268 |
| BUG-0157 | - | - | independently verified and integrated | complete in f8ae742b888eefbecd8d816e2dd96adc689f3602 |
| BUG-0158 | - | - | independently verified and integrated | complete in 93c69af7496f8188c2305342e7c2f344333d0d4f |
| DOCS-0006 | endpoint-002/transports.httpx-02 | 0bc1537be7c2224dfd55a54c7358a208fc1b93d5 | independently verified and integrated | complete in d1a5273bcd810b8da47718eadcabda3c91cb3e74 |
| CONTRACT-0079 | - | - | independently verified and integrated | complete in 7849258fc76cf9dd24604dfd3a1271e0cf909744 |
| BUG-0163 | - | - | independently verified and integrated | complete in d216896a3181cbe8b9bee671e3384d2c29a7ec2a b649575955eca06c96f97979c1cbbb6c4868d83c ca6616c9ffc3da8932aab60223683fc0433ee0b5 2fd14f3a1acc4144432055aff12532bc02b164d5 |
| BUG-0164 | - | - | independently verified and integrated | complete in 7f2868f02c06da2727980faf35e3964267d01d12 |
| DOCS-0007 | - | - | independently verified and integrated | complete in 7494751f8af69bc150126af3890ae0c6ac88156c a591f8908b52b757be12e780c4bf91e14e37c29a |
| TEST-0111 | - | - | independently verified and integrated | complete in 81b4bf8df868d589ab519f15b60795d2f1d31a76 |
| BUG-0165 | endpoint-002/transports.httpx-02 | 25c856d18093968954945aaefffc84cf7325b0e6 | independently verified and integrated | complete in 2769eb3966786a2a15e9dfb62c315746375f0af6 |
| BUG-0166 | endpoint-002/transports.httpx-02 | 0861d7be42498a78973cda1ff681e4b93ad71c17 | independently verified and integrated | complete in d335c8dc117b4694100a645b18debeeb625f357f |
| DOCS-0008 | endpoint-002/transports.httpx-02 | 9ff0bb97e57781d2bdda1239e99909fa7152eb09 | independently verified and integrated | complete in a744ddae53ece267afe7f4eb5ffbe502c76aca16 |
| BUG-0167 | endpoint-002/transports.httpx-02 | eca0c668ff13d5e9e4e0106da82a23c575134d47 | independently verified and integrated | complete in 54a0a0f8afe5dba119820640b9aff017de9e6653 |
| BUG-0168 | endpoint-002/transports.httpx-02 | b74e275c2e2447ca033b1ab5e69a182120823b7c | independently verified and integrated | complete in 04404a66955b2bde497ca2e3cd26dde4e43af218 dba81b8bab292c3d2722f2f593e82495978a4b4a |
| BUG-0169 | - | - | independently verified and integrated | complete in 1f6b5afa6088b8c73b9f20bae39659c20beae228 31d97ec45d6ed13fb860850dae3ae92049c1fccb |
| BUG-0170 | - | - | owner decision | hold for owner |

## Findings

- [SECURITY-0001](../closed.md) · HUNT-002/engine.exchange-01
- [SECURITY-0002](../closed.md) · HUNT-002/engine.exchange-02
- [SECURITY-0003](../closed.md) · HUNT-002/messages.origins-01
- [SECURITY-0004](../closed.md) · HUNT-002/messages.origins-02
- [SECURITY-0005](../closed.md) · HUNT-002/messages.segments-01
- [SECURITY-0006](../closed.md) · HUNT-002/transports.httpx-01
- [SECURITY-0007](../closed.md) · HUNT-002/transports.httpx_messages-01
- [SECURITY-0008](../closed.md) · HUNT-002/transports.log_filter-01
- [BUG-0122](../closed.md) · HUNT-002/adapters.pydantic-01
- [BUG-0123](../closed.md) · HUNT-002/adapters.structure-01
- [BUG-0124](../closed.md) · HUNT-002/engine.exchange-03
- [BUG-0125](../closed.md) · HUNT-002/engine.requests-01
- [BUG-0126](../closed.md) · HUNT-002/messages.options-01
- [SECURITY-0009](../closed.md) · HUNT-002/messages.origins-03
- [SECURITY-0010](../closed.md) · HUNT-002/messages.text-01
- [BUG-0127](../closed.md) · HUNT-002/operations.base-01
- [BUG-0128](../closed.md) · HUNT-002/operations.pages-01
- [CONTRACT-0060](../closed.md) · HUNT-002/operations.pages-02
- [BUG-0129](../closed.md) · HUNT-002/adapters.fields-01
- [BUG-0130](../closed.md) · HUNT-002/adapters.fields-02
- [BUG-0131](../closed.md) · HUNT-002/adapters.generics-01
- [CONTRACT-0061](../closed.md) · HUNT-002/adapters.generics-02
- [BUG-0132](../closed.md) · HUNT-002/adapters.generics-03
- [BUG-0133](../closed.md) · HUNT-002/adapters.msgspec-01
- [COMPATIBILITY-0001](../closed.md) · HUNT-002/adapters.msgspec-02
- [CONTRACT-0062](../closed.md) · HUNT-002/adapters.msgspec-03
- [COMPATIBILITY-0002](../closed.md) · HUNT-002/adapters.msgspec-04
- [CONTRACT-0063](../closed.md) · HUNT-002/adapters.msgspec-05
- [CONTRACT-0064](../closed.md) · HUNT-002/adapters.pydantic-02
- [BUG-0134](../closed.md) · HUNT-002/adapters.pydantic-03
- [BUG-0135](../reports/BUG-0135.md) · HUNT-002/adapters.registry-01
- [CONTRACT-0065](../closed.md) · HUNT-002/adapters.stdlib-01
- [BUG-0136](../closed.md) · HUNT-002/adapters.structure-02
- [CONTRACT-0066](../closed.md) · HUNT-002/adapters.structure-03
- [BUG-0137](../closed.md) · HUNT-002/adapters.structure-04
- [BUG-0138](../closed.md) · HUNT-002/auth.api_key-01
- [CONTRACT-0067](../closed.md) · HUNT-002/auth.renewable-01
- [BUG-0139](../closed.md) · HUNT-002/binding.generics-01
- [CONTRACT-0068](../closed.md) · HUNT-002/binding.generics-02
- [CONTRACT-0069](../closed.md) · HUNT-002/binding.generics-03
- [BUG-0140](../closed.md) · HUNT-002/binding.hints-01
- [BUG-0141](../closed.md) · HUNT-002/binding.hints-02
- [BUG-0142](../closed.md) · HUNT-002/binding.hints-03
- [TEST-0106](../closed.md) · HUNT-002/binding.hints-04
- [CONTRACT-0070](../closed.md) · HUNT-002/binding.plan-01
- [CONCURRENCY-0001](../closed.md) · HUNT-002/cache.sqlite-01
- [DOCS-0001](../closed.md) · HUNT-002/clients.base-01
- [DOCS-0002](../closed.md) · HUNT-002/clients.base-02
- [CONTRACT-0071](../closed.md) · HUNT-002/clients.checks-01
- [BUG-0143](../closed.md) · HUNT-002/codecs.form_codec-01
- [BUG-0144](../closed.md) · HUNT-002/components.base-01
- [BUG-0145](../closed.md) · HUNT-002/engine.hops-01
- [BUG-0146](../closed.md) · HUNT-002/engine.hops-02
- [CONTRACT-0072](../closed.md) · HUNT-002/engine.hops-03
- [BUG-0147](../closed.md) · HUNT-002/engine.hops-04
- [BUG-0148](../closed.md) · HUNT-002/engine.hops-05
- [BUG-0149](../closed.md) · HUNT-002/engine.parts-01
- [DOCS-0003](../closed.md) · HUNT-002/errors.configuration-01
- [DOCS-0004](../closed.md) · HUNT-002/errors.request-01
- [SECURITY-0011](../closed.md) · HUNT-002/messages.addresses-01
- [BUG-0150](../closed.md) · HUNT-002/messages.lines-01
- [CONTRACT-0073](../closed.md) · HUNT-002/messages.method-01
- [BUG-0151](../closed.md) · HUNT-002/messages.options-02
- [CONTRACT-0074](../closed.md) · HUNT-002/messages.options-03
- [BUG-0152](../closed.md) · HUNT-002/messages.query-01
- [CONTRACT-0075](../closed.md) · HUNT-002/messages.query-02
- [TEST-0107](../closed.md) · HUNT-002/messages.response-01
- [OTHER-0001](../closed.md) · HUNT-002/messages.response-02
- [CONTRACT-0076](../closed.md) · HUNT-002/mounts.declared-01
- [BUG-0153](../closed.md) · HUNT-002/operations.arguments-01
- [TYPING-0001](../closed.md) · HUNT-002/operations.blocking-01
- [TEST-0108](../closed.md) · HUNT-002/operations.pages-03
- [CONTRACT-0077](../closed.md) · HUNT-002/pagination.walk-01
- [BUG-0154](../closed.md) · HUNT-002/params.base-01
- [TEST-0109](../closed.md) · HUNT-002/params.query-01
- [DOCS-0005](../closed.md) · HUNT-002/retry.policy-01
- [CONTRACT-0078](../closed.md) · HUNT-002/retry.policy-02
- [BUG-0155](../closed.md) · HUNT-002/retry.policy-03
- [BUG-0156](../closed.md) · HUNT-002/testing.manifest-01
- [BUG-0157](../closed.md) · HUNT-002/testing.sendable-01
- [BUG-0158](../closed.md) · HUNT-002/testing.sendable-02
- [BUG-0159](../closed.md) · HUNT-002/testing.sent_headers-01
- [BUG-0160](../closed.md) · HUNT-002/testing.transport-01
- [BUG-0161](../closed.md) · HUNT-002/transports.checks-01
- [BUG-0162](../closed.md) · HUNT-002/transports.checks-02
- [DOCS-0006](../closed.md) · HUNT-002/transports.httpx-02
- [CONTRACT-0079](../closed.md) · HUNT-002/transports.httpx-03
- [TEST-0110](../closed.md) · HUNT-002/transports.httpx-04
- [BUG-0163](../closed.md) · HUNT-002/transports.httpx_messages-02
- [BUG-0164](../closed.md) · HUNT-002/transports.httpx_messages-03
- [DOCS-0007](../closed.md) · HUNT-002/transports.httpx_messages-04
- [TEST-0111](../closed.md) · HUNT-002/transports.httpx_messages-05
- [BUG-0165](../closed.md) · HUNT-002/twin-01
- [BUG-0166](../closed.md) · HUNT-002/twin-02
- [DOCS-0008](../closed.md) · HUNT-002/twin-04
- [BUG-0167](../closed.md) · HUNT-002/twin-05
- [BUG-0168](../closed.md) · HUNT-002/twin-06
- [BUG-0169](../closed.md) · HUNT-002/twin-07
- [BUG-0170](../reports/BUG-0170.md) · HUNT-002/operations.base-02

## Questions

- [SECURITY-0001](../closed.md) · A login set on the HTTPX client is not seen by the cache, which the guide already warns about for a client you pass in. Should Endpoint (a) stop caching when HTTPX added an `Authorization`, `Proxy-Authorization`, `Cookie` or `X-Api-Key` header, (b) stop caching when it added any header or parameter, or (c) change nothing in the code and complete the warning? Recommended: (a), because it closes the usual cases and ordinary clients keep their cache; (b) closes all, but also ends caching, silently, for a client with an app header, a version parameter or tracing; (c) costs nobody their cache but leaves the leak to whoever misses the warning.
- [SECURITY-0002](../closed.md) · Revalidation signs a request again to save traffic for an auth whose signature covers `If-None-Match`, and that lets an auth that varies its key store one user's page as another's. Should Endpoint (a) drop that, so the cache no longer helps such signatures, (b) keep it but compare the known credential headers and the query first, which leaves the leak for a key in another header, or (c) keep it and document that `apply` must give one credential per call? Recommended: (a), because results stay right, it removes code, and a signature with a time or random number in it was never reused anyway.
- [SECURITY-0003](../closed.md) · Refuse a client or component host that has a port or a user name and also an `@` in its path, such as `http://localhost:8080/@me`, which works today? Recommended: Yes. It has the same form as a password with an unencoded `/`, and `%40` still works in a real path. Hosts without a port or user name, such as `https://cdn.jsdelivr.net/npm/pkg@1.2.3`, stay accepted.
- [SECURITY-0004](../closed.md) · Show only `http://...` in errors and logs for an address that has a port, a user name or an IPv6 host, and also an `@` in its path? Today it is shown whole, and with it a password that has an unencoded `/`. Hiding it means an error about a valid address such as `http://localhost:8080/@me` no longer says where the request went, and one test that asks for it must change; leaving it keeps such passwords in logs. Recommended: hide it, since a leaked password costs more than a vaguer error, and no request changes
- [SECURITY-0005](../closed.md) · Refuse path values with a `.` or `..` part next to a backslash, or followed by a trailing space, `;`, `?` or `#`, though a server that keeps them as text accepts them today? Recommended: Yes. As an identifier such text is rare, and Endpoint cannot tell which server will climb. The `;` part rests on reading Tomcat's source, not on a run.
- [SECURITY-0006](../closed.md) · What may a transport Endpoint makes send to another host? (a) none of the options' `auth=`, `params=`, `Authorization`, `Proxy-Authorization` or `X-Api-Key`, as with cookies today; (b) the same, but `params=` still goes everywhere; or (c) all of it, as now, with the guide naming the exception. Recommended: (a), because the guide promises it and `Client(params=...)` already works so. It costs three setups that work today: a setting such as `params={"v": "2"}` wanted on every host, `auth=httpx2.NetRCAuth()`, which picks a login for each host, and a hand-written `Proxy-Authorization` for a plain HTTP proxy. (b) keeps the first but still leaks a key in the query; (c) breaks nothing and leaves the leak. With (a) or (b), lending your own `httpx2` client brings the old behavior back.
- [BUG-0122](../closed.md) · When code in a model (a validator, `_missing_`, `__post_init__`) fails with an `AttributeError`, `KeyError`, `TypeError` or `ArithmeticError`, should `PydanticAdapter` (a) raise `ResponseValidationError` with the original as its cause, or (b) let it out as Pydantic does, and say so in the errors guide? Recommended: (a), because the guide promises that every exception is an `EndpointError` and `StdlibAdapter` already does this. Its cost: a plain mistake in a validator also reads as a bad response until you look at the cause, and code that catches the raw error stops matching. (b) keeps mistakes obvious, but one unexpected null gets past `except EndpointError`.
- [BUG-0126](../closed.md) · Refuse an empty idempotency key, which is sent today, even on a `GET` or from a blank `HEADERS` default? Recommended: Yes, since no API can recognise a repeat by it, and `None` already means "make one".
- [SECURITY-0010](../closed.md) · Refuse to read any body as `punycode` or `idna`, small ones and a caller's own `Response.text("idna")` included, which work today? Recommended: Yes, since both are encodings for host names, no body is written in them, and `XMLCodec` refuses both already.
- [BUG-0127](../closed.md) · Today a relative next link resolves against the URL requested for the page, even after a redirect (a documented limit). Resolve it against the URL that answered instead? After a redirect to another host, every later page then goes to that host: `Authorization` and query keys stay behind, but the client's other headers go along, including a login kept in a header of your own such as `X-Api-Token`. The redirect itself already sends those today. Recommended: Yes, RFC 3986 5.1.3 says so and `Response.links` already does it.
- [CONTRACT-0060](../closed.md) · Today a page reached through a next link (and `client.follow`) goes without `QUERY_PARAMS` and client `params=`, so an API key kept there is missing from page 2 and that page fails unless the link repeats it. Choose: (A) correct the clients guide only, so such a key must move to `ApiKeyAuth(..., "query")`, which is still added; (B) add the missing ones to same-origin links, which changes links that work today, may break a signed link and makes a walk differ from `follow`; (C) a client setting for it, a new public name. Recommended: A, a link is sent as the API wrote it, and `ApiKeyAuth` already covers a key.
- [BUG-0131](../closed.md) · Should defaults be (a) applied everywhere, which costs 3 to 12 microseconds a row for a generic dataclass that relies on one, and makes a text default that names nothing raise a `DefinitionError` where a field needs it, or (b) left as they are, with a line in the models guide saying to write every argument? Recommended: (a), because the type checker promises a model and the dictionary comes with no error; (b) costs nothing and is fair if you expect nobody to use defaults.
- [BUG-0135](../reports/BUG-0135.md) · Should a Pydantic dataclass held in a standard dataclass be (a) read and sent by Pydantic's rules, or (b) left alone, with a line in the models guide saying to use `PydanticAdapter` for such a model? Recommended: (a), because today an aliased value is silently replaced by its default, and it is what you chose for one on its own (adapters.libraries-01). Its cost: a class with `extra="forbid"` refuses unknown keys that are dropped today, a wrong scalar in a standard dataclass inside it is refused where it passed, and a `SecretStr` is sent as `**********` where it raised. (b) breaks nobody and leaves the silent loss.
- [BUG-0136](../closed.md) · Refuse items for a type declared as `tuple[()]`? Today `StdlibAdapter` returns them, and the other two adapters refuse. Refusing makes a call that works today fail; leaving it keeps the three adapters different. Recommended: leave it, since no API declares a list that is always empty
- [CONTRACT-0066](../closed.md) · Build `Counter`, `OrderedDict` and `defaultdict` as declared? Today each comes back as a plain `dict`, and a `Counter`'s keys stay text. Building them changes the class of a result that works today, and a `defaultdict` then adds a key that is only read; refusing them would make such a model fail; leaving it keeps the wrong keys. Recommended: leave it, since no model here declares one
- [BUG-0137](../closed.md) · Should a flag be read before a later member of a union that also takes the number? Today `Perm | int` gives the plain `3`, because the flag always refuses; with the fix it gives `Perm.READ|WRITE`, and `Perm | bool` gives `Perm.READ` for `true`. The choices are (a) accept that, which changes those two declarations for a caller who compares a plain `Flag` with a number, or (b) leave flags unread everywhere, which keeps every valid flag field failing. Recommended: (a), because `build_union` promises the first member that fits, and `Color | int` with an `IntEnum` already does this.
- [BUG-0139](../closed.md) · Today a `type` alias that names a class's `T` decodes as plain dictionaries, or whatever the server sent, with no error. Open such an alias (a), or leave it and say in the models guide to write `list[T]` out (b)? Under (a) code that works today changes: the same calls give models, so `row["id"]` breaks; data that does not fit the model raises `ResponseValidationError`; and an operation returning such an alias on a component that leaves `T` unfilled raises `DefinitionError`. Recommended: (a). The annotation promises models, and the same annotation written without the alias already behaves so.
- [CONTRACT-0069](../closed.md) · Today `type_argument` and `@mount` raise `DefinitionError` for `Two[int]`. Fill the default (a), which changes only what raised now, or leave it (b), where the user writes both arguments? Recommended: (b), nobody has such a class and the error is clear
- [BUG-0141](../closed.md) · Today an annotation the decorated function wrote is looked up in the decorator's module before the component's body, when the function's own module cannot resolve it. Stop looking there (a), only put the body's classes above the decorator's names (b), or leave it (c)? (a) refuses, with `DefinitionError`, code that works today: a name imported under `TYPE_CHECKING` that the decorator's module imports for real, even when it is the very class meant, and the `g: Theirs` of `test_a_wrapped_declaration_is_read_in_its_own_module`. (b) changes only which class wins where both the body and the decorator's module have the name, passes the whole suite, and leaves the decorator's class used silently where the body has none. Recommended: (a). Endpoint cannot tell the right class from a namesake, no type checker reads the decorator's module, and the error says to import the name.
- [BUG-0142](../closed.md) · Today, under `from __future__ import annotations`, a marker's function is looked up in the module and builtins only: a namesake there is used silently, and a function only in the class body raises `DefinitionError`. Read the body's plain functions first (a), say in the operations guide that an encoder belongs at module level (b), or both? (a) changes which function is called where a method and a module function or builtin share a name and the module's was meant, although without the `__future__` line the method already wins. (b) leaves the wrong function in use. Recommended: (a), it is what Python does without that line, and an operation called `list` is not a plain function, so it hides nothing
- [CONTRACT-0070](../closed.md) · Today the class statement raises `AttributeError` about `__name__`. Raise `DefinitionError` instead (a), which changes only that error's class and words, or leave it (b)? Recommended: (b), nobody does this, and it fails at import on the right line
- [CONCURRENCY-0001](../closed.md) · Delete an expired entry only if it is still the one that was read? Today a fresh entry stored in that instant is deleted too, which costs one full request and never gives a wrong answer. The fix breaks nothing but a subclass that expects `get` to call its own `delete`. Recommended: leave it, since no unforced run lost an entry and the harm is one request
- [BUG-0143](../closed.md) · Write a top-level form key as a nested one is written? Today a direct call to the codec writes Python's own text, such as `Op.GTE`, `True` or `None`. The fix sends another name for an enum, boolean or `datetime` key, and refuses a `None` or tuple key that is accepted today; leaving it affects only direct calls. Recommended: leave it, since no client can meet it
- [BUG-0144](../closed.md) · Today a component's `HOST` needs only an `http` or `https` scheme with `//`, and no `?` or `#`, and its docstring says less is checked than for a client's. Check it as a client's host is checked (a), or keep the lighter check (b)? (a) refuses, when the class is defined, some hosts that deliver requests today: a port above 65535, which wraps round to another port; a port written with a space, `+`, `_` or non-ASCII digits; and a space at the end of a path, sent as `%20`. The other hosts it refuses fail on every call with the built-in transport. IPv6 addresses, user names and passwords, `{region}` in a host name or path and spaces inside a path stay accepted; `:{port}` is refused, and fails today with that transport. Recommended: (a). The client refuses the same forms already, and none of them is written on purpose.
- [BUG-0147](../closed.md) · Drop a `Host` header the caller set when a redirect leads to another origin? Today it is sent on, so another server is asked for the wrong name. Dropping it breaks a redirect to another port or scheme of the same IP address, where the name is still needed; keeping it can bring the answer of the wrong site. Recommended: drop it, as HTTPX does
- [BUG-0148](../closed.md) · Stop at a redirect when a GET uploads from an object that can be read only once? Today the second request carries an empty file and the call succeeds. Stopping makes that call fail with the redirect's status, even where the server does not need the file again; leaving it sends the empty file silently. Recommended: leave it, since nobody was found who uploads a file by GET
- [SECURITY-0011](../closed.md) · Refuse an `@` in a value placed in the port of an address? Today it sends the request to the host named after the `@`. Refusing breaks only an address whose placeholder after the `:` holds a password and the host together; leaving it trusts whoever fills in a port. Recommended: leave it, since nobody writes a placeholder in a port
- [BUG-0150](../closed.md) · Refuse a streamed body that is only the first one or two bytes of a byte order mark? Today it reads as no lines, while `text()` refuses it. Refusing makes a stream that ends quietly today raise; leaving it keeps the two ways of reading different. Recommended: refuse it, since the check is two lines and only this broken body is affected
- [CONTRACT-0073](../closed.md) · Repeat `QUERY` automatically, as `GET` is? Recommended: Yes. RFC 10008 now defines it as safe and idempotent.
- [TYPING-0001](../closed.md) · Today `inspect.signature(find.pages)` is `(*args, **kwargs)` and `get_type_hints` raises `NameError`; calls and type checkers are right. Wrap the two methods (a), after which the parameters are right but the return type reads as one page, not an iterator, and reading an operation takes about 5 microseconds instead of 2, or leave it (b)? Recommended: (b), no tool that needs it is known
- [BUG-0161](../closed.md) · The report's fix also refuses a transport class that works today: one whose `send` has no `self` and whose `functools.wraps` decorator supplies an argument. Should Endpoint (a) accept that and use the report's fix, which refuses every class with a decorated `send(self, request)`, or (b) refuse the class only when that first parameter is named `self`, which breaks nothing that works today but still accepts one that names it otherwise, such as `this`, and fails on its first call as now? Recommended: (b), since `self` is what nearly all code writes and working code keeps working.
- [BUG-0166](../closed.md) · Today every bare `aiter(` or `anext(` call becomes `iter(` or `next(`, even where the module's own function, parameter, local or import has that name, so the twin calls the builtin: wrong results or a `TypeError`, and `--check` passes. Refuse such modules, which also refuses a few whose twin works today (one scope binds the name and another calls the builtin, `aiter = aiter(source)`, or a field so named beside `await anext(x)`), or change nothing, which costs nothing and leaves your own `aiter` or `anext` silently swapped? Recommended: refuse, since no module in the repository is affected and a visible error is better than a wrong twin.
- [BUG-0167](../closed.md) · Today the blocking copy holds different `bytes` (`b"fetch_async"` becomes `b"fetch"`) and different text (`"async with care"` becomes `"with care"`), with no warning. Refuse them, as a plain string holding `fetch_async` or `await ` already is (a), which also refuses a module where the change did no harm, such as a log message, or leave it (b)? Recommended: (a), the copy would send something else
- [BUG-0168](../closed.md) · Today the copy is written and raises `TypeError` on the line's first run. Refuse `builtins.anext` and `builtins.aiter` (a), which also refuses a module that names one without ever calling it, or leave it (b)? `(anext)(x)` and `f = anext` pass under both. Recommended: (b), nobody writes these forms and the copy fails with a clear error
- [BUG-0169](../closed.md) · Today a module that binds `next` or `iter` itself and also calls the builtin `anext` or `aiter` is converted, and its blocking copy may call the module's own one. Should the converter (a) refuse a module that binds the name and calls the async builtin, which also refuses a module whose own `next` is in another scope and whose copy works today, or (b) change nothing, which leaves the wrong call silent? Recommended: (a), the same choice as twin-02, since a visible error is better than a wrong copy.
- [BUG-0170](../reports/BUG-0170.md) · Today a relative next link that points at itself (`items/p2` from `/items/`) is followed one level deeper each time, 1,000 requests and pages by default, then `PaginationError`. Choose: (A) accept it, at the cost of those requests and repeated items, lowered per operation by `page_limit=`; (B) stop when the same link text gives a new address, which still runs to 1,000 for links from `page.response.links` and refuses an API that walks `older/`, `older/` on purpose. Recommended: A, it is what RFC 3986 says, it is bounded, and it needs a broken server that answers at every depth.

## Legacy follow-up

- [HUNT-002/checked-adapters.generics-431](../../../local/endpoint/hunts/002/modules/adapters.generics.md#L431) **U-05**: it happens, and is right. In `class Both(L, R)`, `L` is written without its argument, which means `Any`. For the field, pyright reveals `Unknown` and mypy `Any`, and strict mypy asks for the missing argument. An unfilled parameter is `Any` throughout `StdlibAdapter`, so the dictionary is what was declared. With `L[User]`, both fields are built. Rechecked on 3.12 and 3.14. [BUG-0171](../closed.md) · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-adapters.msgspec-481](../../../local/endpoint/hunts/002/modules/adapters.msgspec.md#L481) **U-90, U-91, U-92** (msgspec parts): real, in adapters.msgspec-01. [BUG-0133](../closed.md) · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-adapters.pydantic-331](../../../local/endpoint/hunts/002/modules/adapters.pydantic.md#L331) **U-24**: true, documented and tested, and no change is worth proposing. `PydanticAdapter().encode(model)` sends `{"v": null}` for a NaN in an `Any` field on Pydantic 2.14.4, and refuses it on 2.4.2. The docstring of `encode` (line 120) says so, and `test_pydantic_never_writes_the_word_nan_for_an_any_field` holds it. By then Pydantic has already written `None`, which looks like the null that a user's own serializer chose, and `test_pydantic_sends_a_null_a_json_serializer_chose` needs that one sent. A `float` field holding NaN is refused. [BUG-0175](../closed.md) · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-adapters.pydantic-332](../../../local/endpoint/hunts/002/modules/adapters.pydantic.md#L332) **U-92** (Pydantic part): real, in adapters.pydantic-01. [BUG-0122](../closed.md) · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-adapters.stdlib-88](../../../local/endpoint/hunts/002/modules/adapters.stdlib.md#L88) **The rest of U-90 to U-92**: the msgspec and Pydantic parts are real and are in adapters.msgspec-01 and adapters.pydantic-01. U-90 does not touch this adapter: a lone surrogate gives an Endpoint error for every type tried. [BUG-0133](../closed.md), [BUG-0122](../closed.md), [CONTRACT-0065](../closed.md) · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-adapters.structure-385](../../../local/endpoint/hunts/002/modules/adapters.structure.md#L385) **adapters.structure-09** (decision, not a U- lead): keep the `Required`/`NotRequired` names in `build_value`, line 90. Rechecked: `type R = Required[date]` in a `TypedDict` still builds a date on 3.12 and 3.14, and mypy and pyright both refuse that alias. Recommended: keep. It is two names on a line that is needed anyway, it has a test, and without it the date would silently stay text. [SIMPLICITY-0001](../closed.md) · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-binding.hints-492](../../../local/endpoint/hunts/002/modules/binding.hints.md#L492) `enclosed_names` is needed, so it stays. With its line removed the full suite still passes on 3.12 and 3.14, but on 3.14 an operation whose return cannot be resolved and whose parameter is `list["Local"]` or `"Local"`, `Local` being an alias in an enclosing function, is then refused; today it resolves. That holds with binding.hints-01 applied too. [TEST-0106](../closed.md) · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-clients.base-218](../../../local/endpoint/hunts/002/modules/clients.base.md#L218) The `trail check` conflict at `endpoint/src/endpoint/clients/base.py:161`, against learning l-a07d795d ("Merge helpers as client methods" is ruled out): a false alarm. **Recommended: change neither the line nor the learning.** - The line is `check_methods("retry=", retry, "next_delay", "should_retry_error")`. It checks a retry policy, and merges nothing. - The learning is still followed: `inherited_maps`, `merge_declared` and `check_bound` are functions below the class, with the reason in a comment above them. - `trail check` no longer reports it. At commit 6d97b68 it gives "no conflicts" against `main` and against `origin/main`, and `clients/base.py` has not changed since `d18b7cb`, so only what `trail` compares changed. Why was not looked into. Run again while verifying: "no conflicts". - If it comes back, replace the learning with one that names the functions: "`merge_declared` and `inherited_maps` as methods of `BaseClient`".  · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-messages.addresses-96](../../../local/endpoint/hunts/002/modules/messages.addresses.md#L96) U-08, a value inside the host name: `https://{region}.api.test` keeps its suffix. `/`, `\` and `#` arrive as `%2F`, `%5C` and `%23`, which httpx2 keeps inside the host name, and `x@evil.test` gives the host `evil.test.api.test`. `https://{host}/x` names any host by design. [SECURITY-0011](../closed.md) · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-messages.async_stream-8](../../../local/endpoint/hunts/002/modules/messages.async_stream.md#L8) The listed doubt, that a closer which raises hides the error that came first. It does not happen with a real connection, and the first error is not lost. - With a made-up HTTPX stream whose close raises, `read()` raises `OSError(close broke)`, and the `ReadError` that came first is its `__context__`. `Stream` does the same. This is what Python does for any `finally`. Run on 3.12 and 3.14 with httpx2 2.18.1, and on 3.12 with 2.0.0. - On 2.18.1 HTTPX closes its own stream when a read fails, so the replacement happens inside HTTPX, before Endpoint's closer runs. A change here would not alter it. - A real server that resets the connection in the middle of a body gives `TransportError` in both modes on all three setups. - Read in httpcore2 and anyio: closing a response only closes the socket or puts the connection back in the pool.  · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-messages.lines-95](../../../local/endpoint/hunts/002/modules/messages.lines.md#L95) U-68, the first half: `iter_lines` reads a `punycode` body wrongly when it arrives in pieces (`b"bcher-fsa2k"` cut after 3 bytes gives other characters, and after 8 an error). It has one cause and one fix with U-42, so it is in messages.text-01, which changes this file too. [SECURITY-0010](../closed.md) · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-messages.lines-96](../../../local/endpoint/hunts/002/modules/messages.lines.md#L96) U-68 names `idna` as well. That does not happen: the same text cut in the same two places is read correctly on 3.12 and 3.14. messages.text-01 refuses `idna` all the same, because it is slow. [SECURITY-0010](../closed.md) · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-mounts.declared-99](../../../local/endpoint/hunts/002/modules/mounts.declared.md#L99) U-75: it is true that no test calls `bind` on a child of a fixed mount and expects a refusal, but the behavior cannot break unnoticed. The child is refused only through the `fixed` set it inherits, and dropping it (`fixed = obj.fixed` to `frozenset()`, or `fixed | statics` to `statics`) fails 4 tests each on 3.12 and 3.14: three `test_binding_a_fixed_value_again_counts_the_same_mount` and the congress `test_no_operation_is_left_uncalled`. The refusal itself is held by `test_a_static_binding_cannot_be_rebound`. Run again while verifying: both mutations fail the same 4 tests on 3.12 and 3.14.  · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-testing.transport-130](../../../local/endpoint/hunts/002/modules/testing.transport.md#L130) U-32 (and U-56): real. The change is in `testing/sendable.py`, so it is testing.sendable-01. [BUG-0157](../closed.md) · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-transports.httpx-466](../../../local/endpoint/hunts/002/modules/transports.httpx.md#L466) U-49, the failed connections (`endpoint/tests/test_transports.py`): not a fault of the suite, as far as could be shown. One full run on 3.14 accepts 270 loopback connections and makes 808 socket pairs, one for nearly every event loop. That is about 1,100 connections. This machine has 16,384 temporary ports, so it takes many runs within the minutes a closed port stays reserved, or another program such as hunt 001's comparison scripts, to use them up. Two full runs side by side, with other agents working and 8,133 ports waiting before them, passed on 3.12 and 3.14. The ports were not used up on purpose, since other agents share them.  · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-transports.httpx_messages-540](../../../local/endpoint/hunts/002/modules/transports.httpx_messages.md#L540) The doubt that HTTP/2 was only tried against a broken response: settled. `endpoint/tests/test_transports.py` was run against an HTTP/2 front of the suite's own server, on 3.14 with httpx2 2.18.1 and on 3.12 with 2.0.0: 102 passed and 20 failed on each. Four failures (`/truncated`) are -02. The other 16 are `test_a_wrong_content_length_is_refused`, in the first line under Minor. [DOCS-0007](../closed.md) · Historical check. Recheck if the documented limits change
- [HUNT-002/checked-transports.sent_cookies-8](../../../local/endpoint/hunts/002/modules/transports.sent_cookies.md#L8) U-84 and U-85 were found while fixing this module. Neither needs a change in it: they are transports.httpx-01 and transports.httpx-02. [SECURITY-0006](../closed.md), [DOCS-0006](../closed.md) · Historical check. Recheck if the documented limits change
