# HUNT-001

- Hunt: finished
- Scope: `endpoint/src/endpoint`
- Commit: e69ba4588b2f
- Focus: none

Historical run. See index for current counts.

Approval and combined check not recorded here.

## Baseline

Every command runs against a copy. `COPY` stands for that copy's root.

| Check | Command | Result |
|---|---|---|
| Environment | `py -3.12 -m venv ENV`, then `ENV/Scripts/python -m pip install httpx2==2.18.1 pydantic==2.14.4 msgspec==0.23.0 pytest hypothesis ruff mypy pyright`. Again with `py -3.14`. Do not install `endpoint` itself: an editable install tests the wrong copy | Python 3.12 and 3.14. The workspace `.venv` cannot run the suite |
| Tests, Python 3.14 | `cd COPY/endpoint`, then `python -m pytest -q` | 2036 passed, 1 skipped |
| Tests, Python 3.12 | The same | 2034 passed, 3 skipped |
| Lint | `cd COPY/endpoint`, then `python -m ruff check src tests examples scripts` | clean |
| Types | `cd COPY/endpoint`, then `python -m mypy` | clean, 232 files |
| Types | `cd COPY/endpoint`, then `python -m pyright` | 0 errors, 0 warnings |
| Docstrings | `python -I .agents/skills/python-coding/scripts/lint_docs.py COPY/endpoint/src` | Compare with the result before the first fix |

## Areas

| Area | Depth | Files |
|---|---|---|
| adapters | deep | `endpoint/src/endpoint/adapters` |
| auth | deep | `endpoint/src/endpoint/auth` |
| binding | standard | `endpoint/src/endpoint/binding` |
| cache | deep | `endpoint/src/endpoint/cache` |
| clients | deep | `endpoint/src/endpoint/clients` |
| codecs | standard | `endpoint/src/endpoint/codecs` |
| components | standard | `endpoint/src/endpoint/components` |
| engine | deep | `endpoint/src/endpoint/engine` |
| errors | standard | `endpoint/src/endpoint/errors` |
| messages | deep | `endpoint/src/endpoint/messages` |
| mounts | standard | `endpoint/src/endpoint/mounts` |
| operations | standard | `endpoint/src/endpoint/operations` |
| pagination | standard | `endpoint/src/endpoint/pagination` |
| params | standard | `endpoint/src/endpoint/params` |
| ratelimit | standard | `endpoint/src/endpoint/ratelimit` |
| retry | standard | `endpoint/src/endpoint/retry` |
| testing | standard | `endpoint/src/endpoint/testing` |
| transports | deep | `endpoint/src/endpoint/transports` |
| twin | standard | `endpoint/src/endpoint/twin.py` |
| skipped | none | `endpoint/src/endpoint/__init__.py`, `endpoint/src/endpoint/adapters/__init__.py`, `endpoint/src/endpoint/auth/__init__.py`, `endpoint/src/endpoint/binding/__init__.py`, `endpoint/src/endpoint/cache/__init__.py`, `endpoint/src/endpoint/clients/__init__.py`, `endpoint/src/endpoint/codecs/__init__.py`, `endpoint/src/endpoint/components/__init__.py`, `endpoint/src/endpoint/engine/__init__.py`, `endpoint/src/endpoint/errors/__init__.py`, `endpoint/src/endpoint/messages/__init__.py`, `endpoint/src/endpoint/mounts/__init__.py`, `endpoint/src/endpoint/operations/__init__.py`, `endpoint/src/endpoint/pagination/__init__.py`, `endpoint/src/endpoint/params/__init__.py`, `endpoint/src/endpoint/ratelimit/__init__.py`, `endpoint/src/endpoint/retry/__init__.py`, `endpoint/src/endpoint/testing/__init__.py`, `endpoint/src/endpoint/transports/__init__.py`, `endpoint/src/endpoint/py.typed` |



## Lanes

| ID | Branch | Candidates | Last check | Next action |
|---|---|---|---|---|
| CONTRACT-0009 | - | 5b35c0673041f2e386cfebc607f1ac91f085ba5b c259ffd3e93408a8985a65b826a38d7b03909c83 | two failures, reverted 6eff4b2a91866a24f32ded0a9c2de48dda8cc90b | review residual scope |

## Findings

- [BUG-0001](../reports/BUG-0001.md) · HUNT-001/adapters.structure-01
- [CONTRACT-0001](../reports/CONTRACT-0001.md) · HUNT-001/adapters.structure-04
- [PERFORMANCE-0001](../reports/PERFORMANCE-0001.md) · HUNT-001/adapters.structure-06
- [BUG-0002](../reports/BUG-0002.md) · HUNT-001/auth.basic-02
- [BUG-0003](../reports/BUG-0003.md) · HUNT-001/cache.sqlite-01
- [BUG-0004](../reports/BUG-0004.md) · HUNT-001/clients.checks-01
- [BUG-0005](../reports/BUG-0005.md) · HUNT-001/codecs.csv_codec-01
- [BUG-0006](../reports/BUG-0006.md) · HUNT-001/codecs.csv_codec-02
- [BUG-0007](../reports/BUG-0007.md) · HUNT-001/codecs.csv_codec-03
- [CONTRACT-0002](../reports/CONTRACT-0002.md) · HUNT-001/codecs.form_codec-01
- [CONTRACT-0003](../reports/CONTRACT-0003.md) · HUNT-001/engine.bodies-02
- [TEST-0001](../reports/TEST-0001.md) · HUNT-001/engine.hops-03
- [BUG-0008](../reports/BUG-0008.md) · HUNT-001/engine.requests-03
- [TEST-0002](../reports/TEST-0002.md) · HUNT-001/engine.requests-04
- [BUG-0009](../reports/BUG-0009.md) · HUNT-001/messages.addresses-01
- [BUG-0010](../reports/BUG-0010.md) · HUNT-001/messages.async_stream-01
- [BUG-0011](../reports/BUG-0011.md) · HUNT-001/messages.response-01
- [BUG-0012](../reports/BUG-0012.md) · HUNT-001/messages.stream-01
- [BUG-0013](../reports/BUG-0013.md) · HUNT-001/messages.template-02
- [BUG-0014](../reports/BUG-0014.md) · HUNT-001/operations.base-07
- [CONTRACT-0004](../reports/CONTRACT-0004.md) · HUNT-001/operations.paged_call-01
- [CONTRACT-0005](../reports/CONTRACT-0005.md) · HUNT-001/params.body-01
- [BUG-0015](../reports/BUG-0015.md) · HUNT-001/testing.router-01
- [BUG-0016](../reports/BUG-0016.md) · HUNT-001/transports.httpx_messages-01
- [CONTRACT-0006](../reports/CONTRACT-0006.md) · HUNT-001/transports.sent_cookies-01
- [CONTRACT-0007](../reports/CONTRACT-0007.md) · HUNT-001/adapters.converter-01
- [BUG-0017](../reports/BUG-0017.md) · HUNT-001/adapters.dictionary-01
- [BUG-0018](../reports/BUG-0018.md) · HUNT-001/adapters.dictionary-02
- [TEST-0003](../reports/TEST-0003.md) · HUNT-001/adapters.dictionary-03
- [CONTRACT-0008](../reports/CONTRACT-0008.md) · HUNT-001/adapters.dumping-01
- [TEST-0004](../reports/TEST-0004.md) · HUNT-001/adapters.dumping-02
- [BUG-0019](../reports/BUG-0019.md) · HUNT-001/adapters.fields-01
- [BUG-0020](../reports/BUG-0020.md) · HUNT-001/adapters.fields-02
- [BUG-0021](../reports/BUG-0021.md) · HUNT-001/adapters.fields-03
- [BUG-0022](../reports/BUG-0022.md) · HUNT-001/adapters.fields-04
- [PERFORMANCE-0002](../reports/PERFORMANCE-0002.md) · HUNT-001/adapters.fields-05
- [TEST-0005](../reports/TEST-0005.md) · HUNT-001/adapters.fields-06
- [BUG-0023](../reports/BUG-0023.md) · HUNT-001/adapters.generics-01
- [BUG-0024](../reports/BUG-0024.md) · HUNT-001/adapters.generics-02
- [CONTRACT-0009](../reports/CONTRACT-0009.md) · HUNT-001/adapters.generics-03
- [BUG-0025](../reports/BUG-0025.md) · HUNT-001/adapters.generics-04
- [BUG-0026](../reports/BUG-0026.md) · HUNT-001/adapters.generics-05
- [TEST-0006](../reports/TEST-0006.md) · HUNT-001/adapters.generics-06
- [TEST-0007](../reports/TEST-0007.md) · HUNT-001/adapters.generics-07
- [TEST-0008](../reports/TEST-0008.md) · HUNT-001/adapters.generics-08
- [TEST-0009](../reports/TEST-0009.md) · HUNT-001/adapters.generics-09
- [TEST-0010](../reports/TEST-0010.md) · HUNT-001/adapters.generics-10
- [BUG-0027](../reports/BUG-0027.md) · HUNT-001/adapters.libraries-01
- [BUG-0028](../reports/BUG-0028.md) · HUNT-001/adapters.libraries-02
- [PERFORMANCE-0003](../reports/PERFORMANCE-0003.md) · HUNT-001/adapters.libraries-03
- [CONTRACT-0010](../reports/CONTRACT-0010.md) · HUNT-001/adapters.libraries-04
- [TEST-0011](../reports/TEST-0011.md) · HUNT-001/adapters.libraries-05
- [TEST-0012](../reports/TEST-0012.md) · HUNT-001/adapters.libraries-06
- [BUG-0029](../reports/BUG-0029.md) · HUNT-001/adapters.msgspec-01
- [BUG-0030](../reports/BUG-0030.md) · HUNT-001/adapters.msgspec-02
- [BUG-0031](../reports/BUG-0031.md) · HUNT-001/adapters.msgspec-03
- [BUG-0032](../reports/BUG-0032.md) · HUNT-001/adapters.msgspec-04
- [BUG-0033](../reports/BUG-0033.md) · HUNT-001/adapters.msgspec-05
- [TEST-0013](../reports/TEST-0013.md) · HUNT-001/adapters.msgspec-06
- [TEST-0014](../reports/TEST-0014.md) · HUNT-001/adapters.msgspec-07
- [CONTRACT-0011](../reports/CONTRACT-0011.md) · HUNT-001/adapters.msgspec-08
- [CONTRACT-0012](../reports/CONTRACT-0012.md) · HUNT-001/adapters.parsing-01
- [TEST-0015](../reports/TEST-0015.md) · HUNT-001/adapters.parsing-02
- [BUG-0034](../reports/BUG-0034.md) · HUNT-001/adapters.pydantic-01
- [BUG-0035](../reports/BUG-0035.md) · HUNT-001/adapters.pydantic-02
- [CONTRACT-0013](../reports/CONTRACT-0013.md) · HUNT-001/adapters.pydantic-03
- [BUG-0036](../reports/BUG-0036.md) · HUNT-001/adapters.pydantic-04
- [BUG-0037](../reports/BUG-0037.md) · HUNT-001/adapters.pydantic-05
- [BUG-0038](../reports/BUG-0038.md) · HUNT-001/adapters.pydantic-06
- [TEST-0016](../reports/TEST-0016.md) · HUNT-001/adapters.pydantic-07
- [BUG-0039](../reports/BUG-0039.md) · HUNT-001/adapters.pydantic-08
- [CONTRACT-0014](../reports/CONTRACT-0014.md) · HUNT-001/adapters.registry-01
- [CONTRACT-0015](../reports/CONTRACT-0015.md) · HUNT-001/adapters.registry-02
- [TEST-0017](../reports/TEST-0017.md) · HUNT-001/adapters.registry-03
- [TEST-0018](../reports/TEST-0018.md) · HUNT-001/adapters.registry-04
- [BUG-0040](../reports/BUG-0040.md) · HUNT-001/adapters.stdlib-01
- [BUG-0041](../reports/BUG-0041.md) · HUNT-001/adapters.stdlib-02
- [TEST-0019](../reports/TEST-0019.md) · HUNT-001/adapters.stdlib-03
- [BUG-0042](../reports/BUG-0042.md) · HUNT-001/adapters.structure-02
- [BUG-0043](../reports/BUG-0043.md) · HUNT-001/adapters.structure-03
- [BUG-0044](../reports/BUG-0044.md) · HUNT-001/adapters.structure-05
- [PERFORMANCE-0004](../reports/PERFORMANCE-0004.md) · HUNT-001/adapters.structure-07
- [TEST-0020](../reports/TEST-0020.md) · HUNT-001/adapters.structure-08
- [SIMPLICITY-0001](../reports/SIMPLICITY-0001.md) · HUNT-001/adapters.structure-09
- [BUG-0045](../reports/BUG-0045.md) · HUNT-001/auth.api_key-01
- [CONTRACT-0016](../reports/CONTRACT-0016.md) · HUNT-001/auth.api_key-02
- [TEST-0021](../reports/TEST-0021.md) · HUNT-001/auth.api_key-03
- [BUG-0046](../reports/BUG-0046.md) · HUNT-001/auth.basic-01
- [TEST-0022](../reports/TEST-0022.md) · HUNT-001/auth.basic-03
- [TEST-0023](../reports/TEST-0023.md) · HUNT-001/auth.bearer-01
- [CONTRACT-0017](../reports/CONTRACT-0017.md) · HUNT-001/auth.none-01
- [CONTRACT-0018](../reports/CONTRACT-0018.md) · HUNT-001/auth.renewable-01
- [BUG-0047](../reports/BUG-0047.md) · HUNT-001/binding.generics-01
- [TEST-0024](../reports/TEST-0024.md) · HUNT-001/binding.generics-02
- [BUG-0048](../reports/BUG-0048.md) · HUNT-001/binding.hints-01
- [BUG-0049](../reports/BUG-0049.md) · HUNT-001/binding.hints-02
- [BUG-0050](../reports/BUG-0050.md) · HUNT-001/binding.hints-03
- [BUG-0051](../reports/BUG-0051.md) · HUNT-001/binding.hints-04
- [TEST-0025](../reports/TEST-0025.md) · HUNT-001/binding.hints-05
- [TEST-0026](../reports/TEST-0026.md) · HUNT-001/binding.plan-01
- [BUG-0052](../reports/BUG-0052.md) · HUNT-001/binding.resolve-01
- [BUG-0053](../reports/BUG-0053.md) · HUNT-001/binding.resolve-02
- [CONTRACT-0019](../reports/CONTRACT-0019.md) · HUNT-001/binding.resolve-03
- [CONTRACT-0020](../reports/CONTRACT-0020.md) · HUNT-001/binding.resolve-04
- [TEST-0027](../reports/TEST-0027.md) · HUNT-001/binding.resolve-05
- [TEST-0028](../reports/TEST-0028.md) · HUNT-001/cache.async_cache-01
- [CONTRACT-0021](../reports/CONTRACT-0021.md) · HUNT-001/cache.cache-01
- [BUG-0054](../reports/BUG-0054.md) · HUNT-001/cache.sqlite-02
- [TEST-0029](../reports/TEST-0029.md) · HUNT-001/cache.sqlite-03
- [TEST-0030](../reports/TEST-0030.md) · HUNT-001/clients.async_client-01
- [BUG-0055](../reports/BUG-0055.md) · HUNT-001/clients.base-01
- [BUG-0056](../reports/BUG-0056.md) · HUNT-001/clients.base-02
- [BUG-0057](../reports/BUG-0057.md) · HUNT-001/clients.base-03
- [BUG-0058](../reports/BUG-0058.md) · HUNT-001/clients.base-04
- [BUG-0059](../reports/BUG-0059.md) · HUNT-001/clients.base-05
- [TEST-0031](../reports/TEST-0031.md) · HUNT-001/clients.base-06
- [TEST-0032](../reports/TEST-0032.md) · HUNT-001/clients.base-07
- [BUG-0060](../reports/BUG-0060.md) · HUNT-001/clients.checks-02
- [BUG-0061](../reports/BUG-0061.md) · HUNT-001/clients.checks-03
- [TEST-0033](../reports/TEST-0033.md) · HUNT-001/clients.checks-04
- [CONTRACT-0022](../reports/CONTRACT-0022.md) · HUNT-001/codecs.base-01
- [CONTRACT-0023](../reports/CONTRACT-0023.md) · HUNT-001/codecs.csv_codec-04
- [CONTRACT-0024](../reports/CONTRACT-0024.md) · HUNT-001/codecs.csv_codec-05
- [BUG-0062](../reports/BUG-0062.md) · HUNT-001/codecs.csv_codec-06
- [BUG-0063](../reports/BUG-0063.md) · HUNT-001/codecs.csv_codec-07
- [TEST-0034](../reports/TEST-0034.md) · HUNT-001/codecs.csv_codec-08
- [BUG-0064](../reports/BUG-0064.md) · HUNT-001/codecs.form_codec-02
- [CONTRACT-0025](../reports/CONTRACT-0025.md) · HUNT-001/codecs.form_codec-03
- [CONTRACT-0026](../reports/CONTRACT-0026.md) · HUNT-001/codecs.form_codec-04
- [TEST-0035](../reports/TEST-0035.md) · HUNT-001/codecs.registry-01
- [TEST-0036](../reports/TEST-0036.md) · HUNT-001/codecs.registry-02
- [CONTRACT-0027](../reports/CONTRACT-0027.md) · HUNT-001/codecs.xml_builder-01
- [TEST-0037](../reports/TEST-0037.md) · HUNT-001/codecs.xml_builder-02
- [BUG-0065](../reports/BUG-0065.md) · HUNT-001/codecs.xml_codec-01
- [BUG-0066](../reports/BUG-0066.md) · HUNT-001/codecs.xml_codec-02
- [PERFORMANCE-0005](../reports/PERFORMANCE-0005.md) · HUNT-001/codecs.xml_codec-03
- [CONTRACT-0028](../reports/CONTRACT-0028.md) · HUNT-001/codecs.xml_codec-04
- [TEST-0038](../reports/TEST-0038.md) · HUNT-001/codecs.xml_codec-05
- [BUG-0067](../reports/BUG-0067.md) · HUNT-001/components.base-01
- [BUG-0068](../reports/BUG-0068.md) · HUNT-001/components.base-02
- [CONTRACT-0029](../reports/CONTRACT-0029.md) · HUNT-001/components.base-03
- [TEST-0039](../reports/TEST-0039.md) · HUNT-001/components.base-04
- [TEST-0040](../reports/TEST-0040.md) · HUNT-001/components.base-05
- [TEST-0041](../reports/TEST-0041.md) · HUNT-001/components.base-06
- [TEST-0042](../reports/TEST-0042.md) · HUNT-001/components.component-01
- [BUG-0069](../reports/BUG-0069.md) · HUNT-001/engine.attempts-01
- [BUG-0070](../reports/BUG-0070.md) · HUNT-001/engine.bodies-01
- [TEST-0043](../reports/TEST-0043.md) · HUNT-001/engine.bodies-03
- [TEST-0044](../reports/TEST-0044.md) · HUNT-001/engine.drivers-01
- [BUG-0071](../reports/BUG-0071.md) · HUNT-001/engine.exchange-01
- [BUG-0072](../reports/BUG-0072.md) · HUNT-001/engine.exchange-02
- [TEST-0045](../reports/TEST-0045.md) · HUNT-001/engine.exchange-03
- [BUG-0073](../reports/BUG-0073.md) · HUNT-001/engine.failures-01
- [TEST-0046](../reports/TEST-0046.md) · HUNT-001/engine.failures-02
- [BUG-0074](../reports/BUG-0074.md) · HUNT-001/engine.hops-01
- [BUG-0075](../reports/BUG-0075.md) · HUNT-001/engine.hops-02
- [TEST-0047](../reports/TEST-0047.md) · HUNT-001/engine.hops-04
- [TEST-0048](../reports/TEST-0048.md) · HUNT-001/engine.hops-05
- [CONTRACT-0030](../reports/CONTRACT-0030.md) · HUNT-001/engine.observers-01
- [BUG-0076](../reports/BUG-0076.md) · HUNT-001/engine.parts-01
- [TEST-0049](../reports/TEST-0049.md) · HUNT-001/engine.parts-02
- [TEST-0050](../reports/TEST-0050.md) · HUNT-001/engine.renewal-01
- [BUG-0077](../reports/BUG-0077.md) · HUNT-001/engine.requests-01
- [BUG-0078](../reports/BUG-0078.md) · HUNT-001/engine.requests-02
- [TEST-0051](../reports/TEST-0051.md) · HUNT-001/engine.requests-05
- [TEST-0052](../reports/TEST-0052.md) · HUNT-001/engine.responses-01
- [CONTRACT-0031](../reports/CONTRACT-0031.md) · HUNT-001/errors.configuration-01
- [CONTRACT-0032](../reports/CONTRACT-0032.md) · HUNT-001/errors.request-01
- [CONTRACT-0033](../reports/CONTRACT-0033.md) · HUNT-001/errors.response-01
- [TEST-0053](../reports/TEST-0053.md) · HUNT-001/errors.rules-01
- [SIMPLICITY-0002](../reports/SIMPLICITY-0002.md) · HUNT-001/errors.rules-02
- [TEST-0054](../reports/TEST-0054.md) · HUNT-001/errors.status-01
- [CONTRACT-0034](../reports/CONTRACT-0034.md) · HUNT-001/errors.transport-01
- [BUG-0079](../reports/BUG-0079.md) · HUNT-001/messages.addresses-02
- [BUG-0080](../reports/BUG-0080.md) · HUNT-001/messages.addresses-03
- [CONTRACT-0035](../reports/CONTRACT-0035.md) · HUNT-001/messages.addresses-04
- [TEST-0055](../reports/TEST-0055.md) · HUNT-001/messages.addresses-05
- [TEST-0056](../reports/TEST-0056.md) · HUNT-001/messages.async_stream-02
- [TEST-0057](../reports/TEST-0057.md) · HUNT-001/messages.async_stream-03
- [TEST-0058](../reports/TEST-0058.md) · HUNT-001/messages.async_stream-04
- [BUG-0081](../reports/BUG-0081.md) · HUNT-001/messages.async_stream-05
- [BUG-0082](../reports/BUG-0082.md) · HUNT-001/messages.lines-01
- [BUG-0083](../reports/BUG-0083.md) · HUNT-001/messages.lines-02
- [TEST-0059](../reports/TEST-0059.md) · HUNT-001/messages.lines-03
- [TEST-0060](../reports/TEST-0060.md) · HUNT-001/messages.media-01
- [BUG-0084](../reports/BUG-0084.md) · HUNT-001/messages.options-01
- [CONTRACT-0036](../reports/CONTRACT-0036.md) · HUNT-001/messages.options-02
- [TEST-0061](../reports/TEST-0061.md) · HUNT-001/messages.options-03
- [BUG-0085](../reports/BUG-0085.md) · HUNT-001/messages.origins-01
- [TEST-0062](../reports/TEST-0062.md) · HUNT-001/messages.origins-02
- [BUG-0086](../reports/BUG-0086.md) · HUNT-001/messages.query-01
- [BUG-0087](../reports/BUG-0087.md) · HUNT-001/messages.query-02
- [TEST-0063](../reports/TEST-0063.md) · HUNT-001/messages.query-03
- [CONTRACT-0037](../reports/CONTRACT-0037.md) · HUNT-001/messages.query-04
- [CONTRACT-0038](../reports/CONTRACT-0038.md) · HUNT-001/messages.request-01
- [BUG-0088](../reports/BUG-0088.md) · HUNT-001/messages.request-02
- [CONTRACT-0039](../reports/CONTRACT-0039.md) · HUNT-001/messages.request-03
- [CONTRACT-0040](../reports/CONTRACT-0040.md) · HUNT-001/messages.request-04
- [CONTRACT-0041](../reports/CONTRACT-0041.md) · HUNT-001/messages.request-05
- [TEST-0064](../reports/TEST-0064.md) · HUNT-001/messages.request-06
- [PERFORMANCE-0006](../reports/PERFORMANCE-0006.md) · HUNT-001/messages.response-02
- [BUG-0089](../reports/BUG-0089.md) · HUNT-001/messages.response-03
- [BUG-0090](../reports/BUG-0090.md) · HUNT-001/messages.response-04
- [TEST-0065](../reports/TEST-0065.md) · HUNT-001/messages.response-05
- [BUG-0091](../reports/BUG-0091.md) · HUNT-001/messages.response-06
- [CONTRACT-0042](../reports/CONTRACT-0042.md) · HUNT-001/messages.segments-01
- [CONTRACT-0043](../reports/CONTRACT-0043.md) · HUNT-001/messages.segments-02
- [TEST-0066](../reports/TEST-0066.md) · HUNT-001/messages.segments-03
- [TEST-0067](../reports/TEST-0067.md) · HUNT-001/messages.segments-04
- [BUG-0092](../reports/BUG-0092.md) · HUNT-001/messages.stream-02
- [TEST-0068](../reports/TEST-0068.md) · HUNT-001/messages.stream-03
- [TEST-0069](../reports/TEST-0069.md) · HUNT-001/messages.stream-04
- [TEST-0070](../reports/TEST-0070.md) · HUNT-001/messages.stream-05
- [TEST-0071](../reports/TEST-0071.md) · HUNT-001/messages.stream-06
- [TEST-0072](../reports/TEST-0072.md) · HUNT-001/messages.stream-07
- [CONTRACT-0044](../reports/CONTRACT-0044.md) · HUNT-001/messages.stream-08
- [BUG-0093](../reports/BUG-0093.md) · HUNT-001/messages.template-01
- [CONTRACT-0045](../reports/CONTRACT-0045.md) · HUNT-001/messages.template-03
- [CONTRACT-0046](../reports/CONTRACT-0046.md) · HUNT-001/messages.template-04
- [CONTRACT-0047](../reports/CONTRACT-0047.md) · HUNT-001/messages.template-05
- [TEST-0073](../reports/TEST-0073.md) · HUNT-001/messages.template-06
- [BUG-0094](../reports/BUG-0094.md) · HUNT-001/messages.text-01
- [TEST-0074](../reports/TEST-0074.md) · HUNT-001/messages.text-02
- [BUG-0095](../reports/BUG-0095.md) · HUNT-001/mounts.decorators-01
- [TEST-0075](../reports/TEST-0075.md) · HUNT-001/mounts.decorators-02
- [CONTRACT-0048](../reports/CONTRACT-0048.md) · HUNT-001/mounts.mount-01
- [BUG-0096](../reports/BUG-0096.md) · HUNT-001/mounts.mount-02
- [TEST-0076](../reports/TEST-0076.md) · HUNT-001/mounts.mount-03
- [BUG-0097](../reports/BUG-0097.md) · HUNT-001/operations.arguments-01
- [BUG-0098](../reports/BUG-0098.md) · HUNT-001/operations.arguments-02
- [TEST-0077](../reports/TEST-0077.md) · HUNT-001/operations.arguments-03
- [BUG-0099](../reports/BUG-0099.md) · HUNT-001/operations.base-01
- [BUG-0100](../reports/BUG-0100.md) · HUNT-001/operations.base-02
- [BUG-0101](../reports/BUG-0101.md) · HUNT-001/operations.base-03
- [TEST-0078](../reports/TEST-0078.md) · HUNT-001/operations.base-04
- [TEST-0079](../reports/TEST-0079.md) · HUNT-001/operations.base-05
- [BUG-0102](../reports/BUG-0102.md) · HUNT-001/operations.base-06
- [BUG-0103](../reports/BUG-0103.md) · HUNT-001/operations.blocking-01
- [TEST-0080](../reports/TEST-0080.md) · HUNT-001/operations.declarator-01
- [TEST-0081](../reports/TEST-0081.md) · HUNT-001/operations.item_page-01
- [CONTRACT-0049](../reports/CONTRACT-0049.md) · HUNT-001/operations.paged_call-02
- [CONTRACT-0050](../reports/CONTRACT-0050.md) · HUNT-001/operations.paged_call-03
- [TEST-0082](../reports/TEST-0082.md) · HUNT-001/operations.paged_call-04
- [CONTRACT-0051](../reports/CONTRACT-0051.md) · HUNT-001/operations.pages-01
- [BUG-0104](../reports/BUG-0104.md) · HUNT-001/operations.pages-02
- [TEST-0083](../reports/TEST-0083.md) · HUNT-001/operations.pages-03
- [TEST-0084](../reports/TEST-0084.md) · HUNT-001/operations.results-01
- [TEST-0085](../reports/TEST-0085.md) · HUNT-001/pagination.async_walk-01
- [CONTRACT-0052](../reports/CONTRACT-0052.md) · HUNT-001/pagination.walk-01
- [TEST-0086](../reports/TEST-0086.md) · HUNT-001/pagination.walk-02
- [TEST-0087](../reports/TEST-0087.md) · HUNT-001/pagination.walk-03
- [BUG-0105](../reports/BUG-0105.md) · HUNT-001/params.base-01
- [CONTRACT-0053](../reports/CONTRACT-0053.md) · HUNT-001/params.base-02
- [CONTRACT-0054](../reports/CONTRACT-0054.md) · HUNT-001/params.base-03
- [CONTRACT-0055](../reports/CONTRACT-0055.md) · HUNT-001/params.body-02
- [TEST-0088](../reports/TEST-0088.md) · HUNT-001/params.header-01
- [TEST-0089](../reports/TEST-0089.md) · HUNT-001/params.location-01
- [TEST-0090](../reports/TEST-0090.md) · HUNT-001/params.query-01
- [BUG-0106](../reports/BUG-0106.md) · HUNT-001/ratelimit.reading-01
- [BUG-0107](../reports/BUG-0107.md) · HUNT-001/ratelimit.reset-01
- [TEST-0091](../reports/TEST-0091.md) · HUNT-001/ratelimit.reset-02
- [TEST-0092](../reports/TEST-0092.md) · HUNT-001/ratelimit.tracker-01
- [BUG-0108](../reports/BUG-0108.md) · HUNT-001/retry.budget-01
- [TEST-0093](../reports/TEST-0093.md) · HUNT-001/retry.budget-02
- [TEST-0094](../reports/TEST-0094.md) · HUNT-001/retry.budget-03
- [CONTRACT-0056](../reports/CONTRACT-0056.md) · HUNT-001/retry.policy-01
- [CONTRACT-0057](../reports/CONTRACT-0057.md) · HUNT-001/retry.policy-02
- [TEST-0095](../reports/TEST-0095.md) · HUNT-001/retry.policy-03
- [TEST-0096](../reports/TEST-0096.md) · HUNT-001/testing.inventory-01
- [BUG-0109](../reports/BUG-0109.md) · HUNT-001/testing.manifest-01
- [TEST-0097](../reports/TEST-0097.md) · HUNT-001/testing.route-01
- [BUG-0110](../reports/BUG-0110.md) · HUNT-001/testing.router-02
- [BUG-0111](../reports/BUG-0111.md) · HUNT-001/testing.router-03
- [CONTRACT-0058](../reports/CONTRACT-0058.md) · HUNT-001/testing.router-04
- [TEST-0098](../reports/TEST-0098.md) · HUNT-001/testing.router-05
- [BUG-0112](../reports/BUG-0112.md) · HUNT-001/testing.transport-01
- [TEST-0099](../reports/TEST-0099.md) · HUNT-001/testing.transport-02
- [TEST-0100](../reports/TEST-0100.md) · HUNT-001/transports.async_httpx-01
- [BUG-0113](../reports/BUG-0113.md) · HUNT-001/transports.checks-01
- [TEST-0101](../reports/TEST-0101.md) · HUNT-001/transports.httpx-01
- [BUG-0114](../reports/BUG-0114.md) · HUNT-001/transports.httpx_messages-02
- [BUG-0115](../reports/BUG-0115.md) · HUNT-001/transports.httpx_messages-03
- [CONTRACT-0059](../reports/CONTRACT-0059.md) · HUNT-001/transports.httpx_messages-04
- [TEST-0102](../reports/TEST-0102.md) · HUNT-001/transports.httpx_messages-05
- [TEST-0103](../reports/TEST-0103.md) · HUNT-001/transports.httpx_messages-06
- [TEST-0104](../reports/TEST-0104.md) · HUNT-001/transports.log_filter-01
- [BUG-0116](../reports/BUG-0116.md) · HUNT-001/transports.sent_cookies-02
- [BUG-0117](../reports/BUG-0117.md) · HUNT-001/twin-01
- [BUG-0118](../reports/BUG-0118.md) · HUNT-001/twin-02
- [BUG-0119](../reports/BUG-0119.md) · HUNT-001/twin-03
- [BUG-0120](../reports/BUG-0120.md) · HUNT-001/twin-04
- [BUG-0121](../reports/BUG-0121.md) · HUNT-001/twin-05
- [TEST-0105](../reports/TEST-0105.md) · HUNT-001/twin-06
- [SIMPLICITY-0003](../reports/SIMPLICITY-0003.md) · HUNT-001/messages.query-05
- [BUG-0171](../reports/BUG-0171.md) · HUNT-001/U-05
- [BUG-0172](../reports/BUG-0172.md) · HUNT-001/U-16/residual
- [BUG-0173](../reports/BUG-0173.md) · HUNT-001/U-20/residual
- [BUG-0174](../reports/BUG-0174.md) · HUNT-001/U-21/residual
- [BUG-0175](../reports/BUG-0175.md) · HUNT-001/U-24/residual
- [BUG-0176](../reports/BUG-0176.md) · HUNT-001/U-39/residual
- [BUG-0177](../reports/BUG-0177.md) · HUNT-001/U-43/residual
- [BUG-0178](../reports/BUG-0178.md) · HUNT-001/U-46/residual
- [TEST-0112](../reports/TEST-0112.md) · HUNT-001/U-64/residual
- [BUG-0179](../reports/BUG-0179.md) · HUNT-001/U-80/residual
- [BUG-0180](../reports/BUG-0180.md) · HUNT-001/original-100
- [BUG-0181](../reports/BUG-0181.md) · HUNT-001/original-101
- [BUG-0182](../reports/BUG-0182.md) · HUNT-001/original-102
- [CONTRACT-0080](../reports/CONTRACT-0080.md) · HUNT-001/auth.none-E1
- [TEST-0113](../reports/TEST-0113.md) · HUNT-001/U-41
- [TEST-0114](../reports/TEST-0114.md) · HUNT-001/U-88

## Questions

- [CONTRACT-0001](../reports/CONTRACT-0001.md) · Build the keys of a mapping as their declared type, and refuse a `NamedTuple`, in the default adapter? Recommended: Yes. A key type with number values, such as `dict[Literal[1, 2], X]`, then raises.
- [BUG-0004](../reports/BUG-0004.md) · May a blocking client refuse an async `refresh`, `apply` or observer when it is created? Recommended: Yes. None of them can work there.
- [BUG-0005](../reports/BUG-0005.md) · Should CSV write `true`/`false` and refuse lists, as queries and forms do? Recommended: Yes.
- [BUG-0006](../reports/BUG-0006.md) · Refuse a CSV row that is too short, or keep `None` and document it? Recommended: Refuse it, as a row that is too long is refused. This breaks files that drop trailing empty cells or end with a footer line.
- [CONTRACT-0003](../reports/CONTRACT-0003.md) · Is it enough to document that a `bytes` field in a model is not sent as a file? Recommended: Yes, for now. Sending it as one needs a new adapter method.
- [BUG-0008](../reports/BUG-0008.md) · Should the type of an uploaded or non-JSON body win over the client's `Content-Type` header? Recommended: Yes.
- [BUG-0009](../reports/BUG-0009.md) · What should a `{placeholder}` in the query part of a path do? Recommended: Refuse it, in declared paths and in relative `request` paths, and point to `Query` or `params=`. The tested fix refuses it only in declared paths and sends it as plain text in `request` paths. Refusing in both is a small change that has not been tested.
- [BUG-0010](../reports/BUG-0010.md) · Should `break` leave a stream open, so the rest can be read? Should a read after closing partway always raise? Recommended: Yes to the first: the connection then stays in use until `close()` or the end of the `with` block. Leave the second as it is, since nobody has written a fix.
- [BUG-0011](../reports/BUG-0011.md) · Give link relations in lower case? Recommended: Yes. They are compared without case in the RFC.
- [BUG-0012](../reports/BUG-0012.md) · Should `break` leave a stream open, so the rest can be read? Should a read after closing partway always raise? Recommended: Yes to the first: the connection then stays in use until `close()` or the end of the `with` block. Leave the second as it is, since nobody has written a fix.
- [BUG-0013](../reports/BUG-0013.md) · What should a `{placeholder}` in the query part of a path do? Recommended: Refuse it, in declared paths and in relative `request` paths, and point to `Query` or `params=`. The tested fix refuses it only in declared paths and sends it as plain text in `request` paths. Refusing in both is a small change that has not been tested.
- [CONTRACT-0004](../reports/CONTRACT-0004.md) · Allow one covariant `TypeVar` for `Result`, and check types for Python 3.14 in CI? Recommended: Yes. CI checks only 3.12, so it cannot see this error.
- [CONTRACT-0005](../reports/CONTRACT-0005.md) · May `Body` refuse a wire name, so that `Body("application/json")` is an error? Recommended: Yes. The alternative makes the first argument the media type, which changes the signature.
- [CONTRACT-0006](../reports/CONTRACT-0006.md) · Should a cookie given to `HTTPXTransport(cookies=...)` stay on the client's own site? Recommended: Yes, for clients Endpoint makes, and not for lent ones. Other credentials already stay. It adds a public field to `Request`. A "no" documents today's behavior.
- [BUG-0017](../reports/BUG-0017.md) · Should every adapter refuse NaN and infinity? Recommended: Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower.
- [BUG-0019](../reports/BUG-0019.md) · Should an operation that returns a `NewType` of `str` give the raw text, as `-> str` does? Recommended: Yes.
- [BUG-0027](../reports/BUG-0027.md) · Send Pydantic dataclasses the way Pydantic models are sent? Recommended: Yes. Aliases are dropped today and a default can replace the value. As with models, a `SecretStr` field would then be sent as `**********`, where today it raises an error.
- [BUG-0032](../reports/BUG-0032.md) · Should every adapter refuse NaN and infinity? Recommended: Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower.
- [CONTRACT-0012](../reports/CONTRACT-0012.md) · Document that a long `Decimal` is rounded, or read exact decimals? Recommended: Document it.
- [BUG-0035](../reports/BUG-0035.md) · Send Pydantic dataclasses the way Pydantic models are sent? Recommended: Yes. Aliases are dropped today and a default can replace the value. As with models, a `SecretStr` field would then be sent as `**********`, where today it raises an error.
- [BUG-0037](../reports/BUG-0037.md) · Should every adapter refuse NaN and infinity? Recommended: Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower.
- [CONTRACT-0014](../reports/CONTRACT-0014.md) · Raise `ConfigurationError` for an adapter with no `convert`, as the engine does? Recommended: Yes. One existing test changes.
- [BUG-0040](../reports/BUG-0040.md) · Should every adapter refuse NaN and infinity? Recommended: Yes. `encode` already promises valid JSON, and msgspec silently sends `null`. It breaks a server that accepts the bare words, and msgspec bodies that contain a null encode about ten times slower.
- [BUG-0043](../reports/BUG-0043.md) · Build the keys of a mapping as their declared type, and refuse a `NamedTuple`, in the default adapter? Recommended: Yes. A key type with number values, such as `dict[Literal[1, 2], X]`, then raises.
- [SIMPLICITY-0001](../reports/SIMPLICITY-0001.md) · The Required/NotRequired branch is reached, against what the finding says: removing it stops conversion for type R = Required[date] in a TypedDict and for convert(v, Required[date]). Keep it and add a test? Recommended: yes, keep the branch and add the test.
- [BUG-0064](../reports/BUG-0064.md) · Support form data escaped in a charset other than UTF-8? Recommended: No. Raise an error instead of losing the letters.
- [CONTRACT-0027](../reports/CONTRACT-0027.md) · Is documenting the required Expat version enough against malicious XML? Recommended: Yes. Refusing at the DOCTYPE costs a second pass over each response.
- [BUG-0067](../reports/BUG-0067.md) · May `check_errors` become a public name in `endpoint.errors`? Recommended: Yes. Components and operations need it, and the layers allow no private place.
- [SIMPLICITY-0002](../reports/SIMPLICITY-0002.md) · Remove the unused `overrides` parameter of the public `status_error`? Recommended: Yes.
- [BUG-0084](../reports/BUG-0084.md) · Should `RequestOptions` refuse a bad time limit when it is built? Recommended: Yes.
- [CONTRACT-0045](../reports/CONTRACT-0045.md) · Fill in a `PathTemplate`'s `params` when they are left out, or make them required? Recommended: Fill them in. The signature stays.
- [BUG-0100](../reports/BUG-0100.md) · May `check_errors` become a public name in `endpoint.errors`? Recommended: Yes. Components and operations need it, and the layers allow no private place.
- [BUG-0102](../reports/BUG-0102.md) · Resolve a relative next link against the page that gave it? Recommended: Yes, as RFC 3986 says. The guide documents the opposite today.
- [CONTRACT-0049](../reports/CONTRACT-0049.md) · Accept that `.items()` on a listing declared `-> None` is no longer a type error? Recommended: Yes.
- [BUG-0112](../reports/BUG-0112.md) · Should `break` leave a stream open, so the rest can be read? Should a read after closing partway always raise? Recommended: Yes to the first: the connection then stays in use until `close()` or the end of the `with` block. Leave the second as it is, since nobody has written a fix.
- [BUG-0117](../reports/BUG-0117.md) · Should `twin` refuse code that it would silently rename? Recommended: Yes.

## Legacy follow-up

- [HUNT-001/original-100](../../../local/endpoint/hunts/001/modules/codecs.csv_codec.md#L828) Misleading blank CSV header diagnostic [BUG-0180](../reports/BUG-0180.md) · Historical proof to verify
- [HUNT-001/original-101](../../../local/endpoint/hunts/001/modules/engine.hops.md#L491) A bodiless 303 redirect retains encoding and language [BUG-0181](../reports/BUG-0181.md) · Historical proof to verify
- [HUNT-001/original-102](../../../local/endpoint/hunts/001/modules/testing.chunks.md#L21) Assigning the exported chunk size has no effect [BUG-0182](../reports/BUG-0182.md) · Historical proof to verify
- [HUNT-001/U-01](../../../local/endpoint/hunts/001/remaining.md#L41) **U-01**, `messages.segments`: A backslash lets a path value reach another path on a Windows server, credential included. [SECURITY-0005](../reports/SECURITY-0005.md) · Linked by behavior and evidence
- [HUNT-001/U-02](../../../local/endpoint/hunts/001/remaining.md#L43) **U-02**, `messages.options`: An empty idempotency key makes a `POST` repeat with no protection. It needs a client with `IDEMPOTENCY_HEADER` set; a key passed as a header does the same. **Retested.** [BUG-0126](../reports/BUG-0126.md) · Linked by behavior and evidence
- [HUNT-001/U-03](../../../local/endpoint/hunts/001/remaining.md#L91) **U-03**, `adapters.generics`: A default written as text gives dictionaries, not models, with no error. **Retested.** [BUG-0131](../reports/BUG-0131.md) · Linked by behavior and evidence
- [HUNT-001/U-04](../../../local/endpoint/hunts/001/remaining.md#L156) **U-04**, `binding.generics`: A `type` alias in a generic component gives dictionaries, with no error. [BUG-0139](../reports/BUG-0139.md) · Linked by behavior and evidence
- [HUNT-001/U-05](../../../local/endpoint/hunts/001/remaining.md#L93) **U-05**, `adapters.generics`: Two generic bases: one field stays a dictionary, with no error. [BUG-0171](../reports/BUG-0171.md) · Expected Any for bare base per 002 adapters.generics Checked
- [HUNT-001/U-06](../../../local/endpoint/hunts/001/remaining.md#L204) **U-06**, `engine.parts`: An async file raises a bare `TypeError` after the request has started. [BUG-0149](../reports/BUG-0149.md) · Linked by behavior and evidence
- [HUNT-001/U-07](../../../local/endpoint/hunts/001/remaining.md#L179) **U-07**, `clients.base`: An `AsyncClient` used in a second `asyncio.run` raises a bare `RuntimeError`. [DOCS-0001](../reports/DOCS-0001.md) · Linked by behavior and evidence
- [HUNT-001/U-08](../../../local/endpoint/hunts/001/remaining.md#L228) **U-08**, `messages.addresses`: A value for a port placeholder can name another host. [SECURITY-0011](../reports/SECURITY-0011.md) · Linked by behavior and evidence
- [HUNT-001/U-09](../../../local/endpoint/hunts/001/remaining.md#L95) **U-09**, `adapters.structure`: An enum's `_missing_` lets a raw `KeyError` out. Any error but `ValueError` or `ArithmeticError` does the same. Includes U-35. **Retested.** [BUG-0123](../reports/BUG-0123.md) · Linked by behavior and evidence
- [HUNT-001/U-10](../../../local/endpoint/hunts/001/remaining.md#L173) **U-10**, `cache.sqlite`: `get` deletes an expired row by key after releasing the lock, so a value set in between is lost. Shown by forcing the order, and 3,000 unforced rounds lost none. [CONCURRENCY-0001](../reports/CONCURRENCY-0001.md) · Linked by behavior and evidence
- [HUNT-001/U-11](../../../local/endpoint/hunts/001/remaining.md#L206) **U-11**, `engine.requests`: A `Content-Type` set by an operation or a call replaces the multipart one, and the boundary is lost. [BUG-0125](../reports/BUG-0125.md) · Linked by behavior and evidence
- [HUNT-001/U-12](../../../local/endpoint/hunts/001/remaining.md#L46) **U-12**, `adapters.registry`: A Pydantic dataclass inside a standard dataclass loses its alias: the field silently takes its default. [BUG-0135](../reports/BUG-0135.md) · Linked by behavior and evidence
- [HUNT-001/U-13](../../../local/endpoint/hunts/001/remaining.md#L230) **U-13**, `messages.origins`: A password that starts with digits and then has `/`, `?` or `#`, or one in a URL with no scheme, still shows in errors. [SECURITY-0003](../reports/SECURITY-0003.md), [SECURITY-0004](../reports/SECURITY-0004.md) · Linked by behavior and evidence
- [HUNT-001/U-14](../../../local/endpoint/hunts/001/remaining.md#L98) **U-14**, `adapters.structure`: `convert([1], tuple[()])` returns `(1,)`, where Pydantic refuses it. **Retested.** [BUG-0136](../reports/BUG-0136.md) · Linked by behavior and evidence
- [HUNT-001/U-15](../../../local/endpoint/hunts/001/remaining.md#L100) **U-15**, `adapters.structure`: `Counter[date]` keeps text keys and gives a plain dictionary. **Retested.** [CONTRACT-0066](../reports/CONTRACT-0066.md) · Linked by behavior and evidence
- [HUNT-001/U-16](../../../local/endpoint/hunts/001/remaining.md#L102) **U-16**, `adapters.fields`: The default of a `*Ts` is ignored, and `class P[A, B = A]` used as `P[Card]` leaves `B` a dictionary. [BUG-0131](../reports/BUG-0131.md), [CONTRACT-0069](../reports/CONTRACT-0069.md), [BUG-0172](../reports/BUG-0172.md) · Linked by behavior and evidence
- [HUNT-001/U-17](../../../local/endpoint/hunts/001/remaining.md#L104) **U-17**, `adapters.fields`: A Protocol without `@runtime_checkable` as a field type raises a bare `TypeError`. **Retested.** [BUG-0130](../reports/BUG-0130.md) · Linked by behavior and evidence
- [HUNT-001/U-18](../../../local/endpoint/hunts/001/remaining.md#L106) **U-18**, `adapters.generics`: `fill_parameters(tuple[date, *tuple[T, ...]], {T: int})` drops the star. [BUG-0132](../reports/BUG-0132.md) · Linked by behavior and evidence
- [HUNT-001/U-19](../../../local/endpoint/hunts/001/remaining.md#L158) **U-19**, `binding.generics`: `type_argument` returns `Ts` itself for a class whose `*Ts` was never filled, instead of raising. [CONTRACT-0068](../reports/CONTRACT-0068.md) · Linked by behavior and evidence
- [HUNT-001/U-20](../../../local/endpoint/hunts/001/remaining.md#L108) **U-20**, `adapters.msgspec`: A body with both a msgspec struct and a `str` subclass is refused. **Retested.** [BUG-0173](../reports/BUG-0173.md) · Linked by behavior and evidence
- [HUNT-001/U-21](../../../local/endpoint/hunts/001/remaining.md#L110) **U-21**, `adapters.msgspec`: On msgspec 0.18.4 an enum with a float value raises a bare `EncodeError`, and unhashable items for `set[Any]` raise `DefinitionError`. [COMPATIBILITY-0001](../reports/COMPATIBILITY-0001.md), [BUG-0174](../reports/BUG-0174.md) · Linked by behavior and evidence
- [HUNT-001/U-22](../../../local/endpoint/hunts/001/remaining.md#L181) **U-22**, `clients.base, components.base`: `url_for` does not document the `DefinitionError` it can raise. [DOCS-0002](../reports/DOCS-0002.md) · Linked by behavior and evidence
- [HUNT-001/U-23](../../../local/endpoint/hunts/001/remaining.md#L199) **U-23**, `components.base`: A `HOST` with a bad port or spaces is not refused, as a client's now is. **Retested.** [BUG-0144](../reports/BUG-0144.md) · Linked by behavior and evidence
- [HUNT-001/U-24](../../../local/endpoint/hunts/001/remaining.md#L113) **U-24**, `adapters.pydantic`: **Documented limit**, in the docstring. On Pydantic 2.14.4 a NaN or infinity in an `Any` field is sent as `null`, not refused, because it looks the same as a null a serializer chose. From adapters.pydantic-05. [BUG-0175](../reports/BUG-0175.md) · Linked by behavior and evidence
- [HUNT-001/U-25](../../../local/endpoint/hunts/001/remaining.md#L116) **U-25**, `adapters.generics`: A text default that names an earlier parameter, `class LT[A, B = "list[A]"]` with `LT[int]` in a subclass, now raises `DefinitionError` even when `B` is unused. It worked before adapters.generics-01. [BUG-0131](../reports/BUG-0131.md) · Linked by behavior and evidence
- [HUNT-001/U-26](../../../local/endpoint/hunts/001/remaining.md#L160) **U-26**, `binding.hints`: On 3.14, in a component with an operation named `list` and a `list[int]` annotation, a nested class that shares its name with a module class is silently read as the module's. [BUG-0140](../reports/BUG-0140.md) · Linked by behavior and evidence
- [HUNT-001/U-27](../../../local/endpoint/hunts/001/remaining.md#L163) **U-27**, `binding.hints`: In the same kind of component, a `type` alias declared in the body is refused as a name that cannot be resolved. [BUG-0140](../reports/BUG-0140.md) · Linked by behavior and evidence
- [HUNT-001/U-28](../../../local/endpoint/hunts/001/remaining.md#L165) **U-28**, `binding.plan`: `plan_binding` on a `functools.partial` raises a bare `AttributeError`. [CONTRACT-0070](../reports/CONTRACT-0070.md) · Linked by behavior and evidence
- [HUNT-001/U-29](../../../local/endpoint/hunts/001/remaining.md#L120) **U-29**, `adapters.structure`: A list, set or deque subclass whose constructor raises something other than `TypeError` or `ValueError` lets it out raw. From adapters.structure-05. **Retested.** [BUG-0123](../reports/BUG-0123.md) · Linked by behavior and evidence
- [HUNT-001/U-30](../../../local/endpoint/hunts/001/remaining.md#L167) **U-30**, `binding.hints`: When only a type checker can import a name in a decorated operation's module, a class of that name in the decorator's module is used silently. A class in the component's body loses to it too. [BUG-0141](../reports/BUG-0141.md) · Linked by behavior and evidence
- [HUNT-001/U-31](../../../local/endpoint/hunts/001/remaining.md#L303) **U-31**, `testing.transport`: A `[` in a URL's user name lets a raw `ValueError` out of the mock transport, while the real one sends it. [BUG-0160](../reports/BUG-0160.md) · Linked by behavior and evidence
- [HUNT-001/U-32](../../../local/endpoint/hunts/001/remaining.md#L305) **U-32**, `testing.transport`: The mock takes a wrong `Content-Length` on a request with `files`; the real transport refuses it. Includes U-56. [BUG-0157](../reports/BUG-0157.md) · Linked by behavior and evidence
- [HUNT-001/U-33](../../../local/endpoint/hunts/001/remaining.md#L307) **U-33**, `testing.sent_headers`: `.keys()`, `.items()`, `.copy()` and `.pop()` of recorded headers still depend on case, so a test that a credential is absent from `headers.keys()` can pass wrongly. From testing.router-02. [BUG-0159](../reports/BUG-0159.md) · Linked by behavior and evidence
- [HUNT-001/U-34](../../../local/endpoint/hunts/001/remaining.md#L123) **U-34**, `adapters.msgspec_adapter, adapters.pydantic`: A stdlib dataclass whose `__post_init__` raises an `ArithmeticError`, such as `Decimal("n/a")`, escapes `convert` and `decode` as the raw error instead of a `ResponseValidationError`; `StdlibAdapter` had the same fault (structure-05). From adapters.structure-05. **Retested.** [BUG-0133](../reports/BUG-0133.md), [BUG-0122](../reports/BUG-0122.md) · Linked by behavior and evidence
- [HUNT-001/U-35](../../../local/endpoint/hunts/001/remaining.md#L435) **U-35** and **U-56** repeat U-09 and U-32. [BUG-0123](../reports/BUG-0123.md) · Linked by behavior and evidence
- [HUNT-001/U-36](../../../local/endpoint/hunts/001/remaining.md#L147) **U-36**, `auth.api_key`: `ApiKeyAuth("k", Op.GTE, "query")` with an enum name sends `Op.GTE=k` instead of `gte=k`. From engine.requests-02. **Retested.** [BUG-0138](../reports/BUG-0138.md) · Linked by behavior and evidence
- [HUNT-001/U-37](../../../local/endpoint/hunts/001/remaining.md#L189) **U-37**, `codecs.form`: `FormCodec().encode()` called directly writes top-level keys as Python text (`Op.GTE=1`, `True=2`) while nested keys are converted; bodies sent through a client are not affected. From engine.requests-02. **Retested.** [BUG-0143](../reports/BUG-0143.md) · Linked by behavior and evidence
- [HUNT-001/U-38](../../../local/endpoint/hunts/001/remaining.md#L432) **U-38**, an enum name in `QUERY_PARAMS` sent beside a request parameter of the same wire name: no longer happens in any of six ways tried, probably since clients.base-04.  · Absent in six attempts. Recheck enum alias collisions if merging changes
- [HUNT-001/U-39](../../../local/endpoint/hunts/001/remaining.md#L232) **U-39**, `messages.options`: A custom `Collection` in `RequestOptions.params` that can only be iterated once, but is not an `Iterator`, is used up when the options are made, so nothing is sent for it and no error is raised. From engine.requests-01. **Retested.** [BUG-0176](../reports/BUG-0176.md) · Linked by behavior and evidence
- [HUNT-001/U-40](../../../local/endpoint/hunts/001/remaining.md#L348) **U-40**, `docs.reliability`: `docs/guides/reliability.md` near line 62 says to override `should_retry` to read an API's own signal, without saying that statuses in `statuses` are repeated whatever it returns, as the docstring now does. From retry.policy-01. [DOCS-0005](../reports/DOCS-0005.md) · Linked by behavior and evidence
- [HUNT-001/U-41](../../../local/endpoint/hunts/001/remaining.md#L6) See 9e46a38 and remaining.md. [TEST-0113](../reports/TEST-0113.md) · Applied in 9e46a38 and regression checked
- [HUNT-001/U-42](../../../local/endpoint/hunts/001/remaining.md#L236) **U-42**, `messages.text`: A response charset of `punycode` makes `CSVCodec` decoding slower than the body grows (50 KB took 0.09 s, 200 KB took 0.75 s), so a hostile server could hold up a client; `Response.text()` and `FormCodec` probably behave the same but were not tested. From codecs.xml_codec-01. [SECURITY-0010](../reports/SECURITY-0010.md) · Linked by behavior and evidence
- [HUNT-001/U-43](../../../local/endpoint/hunts/001/remaining.md#L240) **U-43**, `messages.query`: A very deeply nested form body (about 1,000 levels or more) still raises a bare `RecursionError` from `flatten_pairs` instead of a `RequestEncodingError`. A list 100,000 levels deep does the same in `RequestOptions` (`params`, `timeout`) and in `PydanticAdapter.convert` to an enum. From adapters.stdlib-02. **Retested.** [BUG-0152](../reports/BUG-0152.md), [CONTRACT-0074](../reports/CONTRACT-0074.md), [BUG-0177](../reports/BUG-0177.md) · Linked by behavior and evidence
- [HUNT-001/U-44](../../../local/endpoint/hunts/001/remaining.md#L150) **U-44**, `auth.renewable`: The `refresh` docstring says its error reaches the caller, but under a call deadline a timeout there may arrive as `DeadlineExceededError`; read in the code, not run. From auth.renewable-01. [CONTRACT-0067](../reports/CONTRACT-0067.md) · Linked by behavior and evidence
- [HUNT-001/U-45](../../../local/endpoint/hunts/001/remaining.md#L262) **U-45**, `operations.pages`: `QUERY_PARAMS` is not sent on pages reached through a link, though `docs/guides/clients.md` says it is sent with every request; the pagination guide and the `url_call` docstring now describe the present behaviour (operations.pages-01), so either those or the clients guide must change. From operations.pages-01. [CONTRACT-0060](../reports/CONTRACT-0060.md) · Linked by behavior and evidence
- [HUNT-001/U-46](../../../local/endpoint/hunts/001/remaining.md#L193) **U-46**, `codecs.xml_codec`: A `utf-7` body holding a lone surrogate puts that one body character into the error message (`can't encode character '\ud800'`). From codecs.xml_codec-01. [BUG-0178](../reports/BUG-0178.md) · Linked by behavior and evidence
- [HUNT-001/U-47](../../../local/endpoint/hunts/001/remaining.md#L48) **U-47**, `operations.pages`: **Documented limit**, in the pagination guide. A relative next link after a redirected page resolves against the URL requested for that page, not the one the redirect ended at, so it can ask for the wrong address (`/v2/p3` instead of `/moved/deep/p3`); `Response.links` does use the redirect's target. From operations.base-06. [BUG-0127](../reports/BUG-0127.md) · Linked by behavior and evidence
- [HUNT-001/U-48](../../../local/endpoint/hunts/001/remaining.md#L267) **U-48**, `operations.pages`: A server whose next link to itself is a relative path (`items/p2` from `/items/`) used to stop with `PaginationError` after 2 requests; it now asks for `/items/items/p2` and so on until `page_limit` (1000). From operations.base-06. [BUG-0170](../reports/BUG-0170.md) · Linked by behavior and evidence
- [HUNT-001/U-49](../../../local/endpoint/hunts/001/remaining.md#L362) **U-49**, `tests.test_transports`: Several tests failed once with "All connection attempts failed" when full test runs overlapped, and one overlapping 3.12 run hung at about 85% for 15 minutes; each passed when rerun, and the hanging test was not identified. Probable cause: our own comparison scripts used up the local ports. From operations.base-06.  · Inconclusive per 002 transports.httpx Checked. Recheck under load
- [HUNT-001/U-50](../../../local/endpoint/hunts/001/remaining.md#L271) **U-50**, `operations.pages`: On a walk, a header built from a one-shot iterator other than a generator (`map`, `iter(list)`, a file, a custom class) is still sent empty from page 2, as is a generator's when `next_page` returns new `options`; operations.base-03 fixed generators only. From operations.base-03. [BUG-0128](../reports/BUG-0128.md) · Linked by behavior and evidence
- [HUNT-001/U-51](../../../local/endpoint/hunts/001/remaining.md#L276) **U-51**, `operations.pages`: When the client's `IDEMPOTENCY_HEADER` on a POST walk is built from a generator, pages 2 and later now send page 1's key (they sent an empty one before), though the guide says a key covers the first page only. From operations.base-03. [BUG-0128](../reports/BUG-0128.md) · Linked by behavior and evidence
- [HUNT-001/U-52](../../../local/endpoint/hunts/001/remaining.md#L367) **U-52**, `tests.test_binding`: No test fails if either guard of the operations.base-03 fix is removed (the same `options` object in operations/base.py, `sent[name] is value` in operations/pages.py). From operations.base-03. [TEST-0108](../reports/TEST-0108.md) · Linked by behavior and evidence
- [HUNT-001/U-53](../../../local/endpoint/hunts/001/remaining.md#L54) **U-53**, `messages.origins`: `str(request)` still shows a password that starts with `/`, `?` or `#` (`http://user:/SECRET@h.test/x`), and text from malformed URLs with no `//` authority (`user:SECRET/x@h.test/x`, `http:///SECRET/x@h.test/x`); related to U-13. From transports.httpx_messages-03. **Retested.** [SECURITY-0003](../reports/SECURITY-0003.md), [SECURITY-0004](../reports/SECURITY-0004.md) · Linked by behavior and evidence
- [HUNT-001/U-54](../../../local/endpoint/hunts/001/remaining.md#L311) **U-54**, `testing.sendable`: The mock accepts two spellings of `Content-Length` with different values, keeping the last, which the real transport refuses. From transports.httpx_messages-02. [BUG-0158](../reports/BUG-0158.md) · Linked by behavior and evidence
- [HUNT-001/U-55](../../../local/endpoint/hunts/001/remaining.md#L320) **U-55**, `transports.httpx_messages`: `Transfer-Encoding: gzip` gives a `TransportError` ("it is not valid HTTP"), which may be repeated although the request can never be sent, and the mock accepts it. From transports.httpx_messages-02. [BUG-0164](../reports/BUG-0164.md) · Linked by behavior and evidence
- [HUNT-001/U-56](../../../local/endpoint/hunts/001/remaining.md#L435) **U-35** and **U-56** repeat U-09 and U-32. [BUG-0157](../reports/BUG-0157.md) · Linked by behavior and evidence
- [HUNT-001/U-57](../../../local/endpoint/hunts/001/remaining.md#L59) **U-57**, `engine.hops`: A 303 that turns a POST into a GET drops `Content-Type` but keeps a `Content-Length` the caller set, so the redirected GET always fails (reproduced blocking and async). From transports.httpx_messages-02. **Retested.** [BUG-0145](../reports/BUG-0145.md) · Linked by behavior and evidence
- [HUNT-001/U-58](../../../local/endpoint/hunts/001/remaining.md#L208) **U-58**, `engine.hops`: A redirect to a `Location` such as `:a:b@h.test/x` raises a raw `ValueError` from HTTPX instead of an `EndpointError`. From transports.httpx_messages-03. **Retested.** [BUG-0146](../reports/BUG-0146.md) · Linked by behavior and evidence
- [HUNT-001/U-59](../../../local/endpoint/hunts/001/remaining.md#L63) **U-59**, `transports.httpx_messages`: A response with a malformed header line raises a `TransportError` that quotes the raw line in its message and cause; a malformed `Set-Cookie` would probably be quoted too (not tested). From transports.httpx_messages-02. [SECURITY-0007](../reports/SECURITY-0007.md) · Linked by behavior and evidence
- [HUNT-001/U-60](../../../local/endpoint/hunts/001/remaining.md#L324) **U-60**, `transports.httpx_messages`: Over HTTP/2 a body shorter than the response's `content-length` escapes as a raw `h2` error, and a bad response `content-length` is reported as a fault of the request's body. From transports.httpx_messages-02. [BUG-0163](../reports/BUG-0163.md) · Linked by behavior and evidence
- [HUNT-001/U-61](../../../local/endpoint/hunts/001/remaining.md#L430) **U-61**, spread `bytes` raising a raw `JSONDecodeError`: fixed by operations.arguments-02. [BUG-0098](../reports/BUG-0098.md) · Resolved by HUNT-001/operations.arguments-02
- [HUNT-001/U-62](../../../local/endpoint/hunts/001/remaining.md#L297) **U-62**, `params.base`: A user's `Param` subclass that returns `Location.QUERY` without subclassing `Query` passes `check_operations`, then raises a bare `AssertionError` when called. From params.base-01. [BUG-0154](../reports/BUG-0154.md) · Linked by behavior and evidence
- [HUNT-001/U-63](../../../local/endpoint/hunts/001/remaining.md#L371) **U-63**, `tests.test_transports`: No test fails if the `"illegal" not in text` guard in `translate_errors` is removed. From transports.httpx_messages-02. [TEST-0111](../reports/TEST-0111.md) · Linked by behavior and evidence
- [HUNT-001/U-64](../../../local/endpoint/hunts/001/remaining.md#L374) **U-64**, `tests.test_adapters`: No test fails if `if len(found) < 2: raise` is removed from `AdapterRegistry.encode`; it matters only for a subclass whose `pick_adapter` raises its own `DefinitionError`. From adapters.registry-02. [TEST-0112](../reports/TEST-0112.md) · Linked by behavior and evidence
- [HUNT-001/U-65](../../../local/endpoint/hunts/001/remaining.md#L67) **U-65**, `errors.request`: The `RequestValidationError` docstring says such a request never leaves the process, but for a wrong `Content-Length` the server has already received the request line and the headers when it is raised (run against a local socket). From errors.request-01. [DOCS-0004](../reports/DOCS-0004.md) · Linked by behavior and evidence
- [HUNT-001/U-66](../../../local/endpoint/hunts/001/remaining.md#L255) **U-66**, `mounts.declared`: A nested mount that fixes a value with no path text (`None`) over an already fixed one raises `RequestValidationError` instead of `DefinitionError`, and names neither the mount nor the parameter. From messages.segments-01. [CONTRACT-0076](../reports/CONTRACT-0076.md) · Linked by behavior and evidence
- [HUNT-001/U-67](../../../local/endpoint/hunts/001/remaining.md#L34) **U-67**, `engine.exchange`: **Documented limit.** A credential set on a lent `httpx2.Client` (its `headers=`; probably its `auth=`, not tried) is not part of the cache key, so two clients with different credentials sharing one store can get each other's answers: bob is given `{'me': 'ada'}`. The reliability guide says so, and to pass the credential to Endpoint or give each such client its own store. Listed as high at first by mistake. Work left: decide whether Endpoint should refuse or detect it. From engine.exchange-01. **Retested.** [SECURITY-0001](../reports/SECURITY-0001.md) · Linked by behavior and evidence
- [HUNT-001/U-68](../../../local/endpoint/hunts/001/remaining.md#L245) **U-68**, `messages.lines`: `iter_lines` decodes a `punycode` or `idna` body piece by piece, which can give wrong text where `text()` is right, and gives no lines for a body that is only a cut-off UTF-8 byte order mark, which `text()` refuses. From messages.lines-02. [SECURITY-0010](../reports/SECURITY-0010.md) · Punycode linked. IDNA disproved per messages.lines Checked
- [HUNT-001/U-69](../../../local/endpoint/hunts/001/remaining.md#L222) **U-69**, `errors.configuration`: The `ConfigurationError` docstring lists its causes without the new one from adapters.registry-01, an adapter with no `convert()`. From errors.configuration-01. [DOCS-0003](../reports/DOCS-0003.md) · Linked by behavior and evidence
- [HUNT-001/U-70](../../../local/endpoint/hunts/001/remaining.md#L249) **U-70**, `messages.options`: `RequestOptions(timeout=10**400)` is accepted and raises a raw `OverflowError` on a real transport; `deadline=10**400` does so on the mock too. From messages.options-01. **Retested.** [BUG-0151](../reports/BUG-0151.md), [CONTRACT-0074](../reports/CONTRACT-0074.md) · Linked by behavior and evidence
- [HUNT-001/U-71](../../../local/endpoint/hunts/001/remaining.md#L183) **U-71**, `clients.checks`: The client's time limits refuse `Fraction` and numpy integers, which per-call options accept. From messages.options-01. **Retested.** [CONTRACT-0071](../reports/CONTRACT-0071.md) · Linked by behavior and evidence
- [HUNT-001/U-72](../../../local/endpoint/hunts/001/remaining.md#L211) **U-72**, `engine.exchange`: With an auth whose `apply()` gives a different credential each time it is called, a revalidation can store one credential's body under another's key (before these fixes too; needs a contrived auth). From engine.exchange-01. [SECURITY-0002](../reports/SECURITY-0002.md) · Linked by behavior and evidence
- [HUNT-001/U-73](../../../local/endpoint/hunts/001/remaining.md#L128) **U-73**, `adapters.fields`: An operation whose response is a `type` alias of itself (`type A = A`) hangs instead of raising a `DefinitionError`; `open_alias` probably follows it for ever (cause read, not traced). From mounts.mount-02. [BUG-0129](../reports/BUG-0129.md) · Linked by behavior and evidence
- [HUNT-001/U-74](../../../local/endpoint/hunts/001/remaining.md#L280) **U-74**, `operations.arguments`: Spread `bytes` such as `b"9" * 5000` or `b"[" * 100000` still raise a raw `ValueError` or `RecursionError`. From operations.arguments-02. **Retested.** [BUG-0153](../reports/BUG-0153.md) · Linked by behavior and evidence
- [HUNT-001/U-75](../../../local/endpoint/hunts/001/remaining.md#L378) **U-75**, `tests.test_binding`: No test checks that `bind` is refused on a child of a mount whose value is fixed. From mounts.mount-03.  · Coverage confirmed in 002 mounts.declared. Recheck after bind changes
- [HUNT-001/U-76](../../../local/endpoint/hunts/001/remaining.md#L334) **U-76**, `twin`: `from asyncio.tasks import sleep` followed by `await sleep(1)` is accepted and becomes `sleep(1)`, a coroutine nobody awaits; only the module named exactly `asyncio` is refused. From twin-03. [BUG-0165](../reports/BUG-0165.md) · Linked by behavior and evidence
- [HUNT-001/U-77](../../../local/endpoint/hunts/001/remaining.md#L337) **U-77**, `twin`: A bytes literal is renamed silently (`x = b"mode_async"` becomes `b"mode"`); the check for strings covers only `str`. From twin-01. [BUG-0167](../reports/BUG-0167.md) · Linked by behavior and evidence
- [HUNT-001/U-78](../../../local/endpoint/hunts/001/remaining.md#L215) **U-78**, `engine.hops`: A redirected GET with a multipart reader that has `read` but no `seek` is sent again with the file empty, and the call succeeds; `redirect_request` keeps `files` and never checks `request.is_replayable`. From engine.parts-01. [BUG-0148](../reports/BUG-0148.md) · Linked by behavior and evidence
- [HUNT-001/U-79](../../../local/endpoint/hunts/001/remaining.md#L339) **U-79**, `twin`: `builtins.anext(...)`, `anext` or `aiter` passed as a value (`f = anext`) and `c.aclosing` under `import contextlib as c` are neither rewritten nor refused; the first two fail when the twin runs. From twin-02. [BUG-0165](../reports/BUG-0165.md), [BUG-0168](../reports/BUG-0168.md) · Linked by behavior and evidence
- [HUNT-001/U-80](../../../local/endpoint/hunts/001/remaining.md#L342) **U-80**, `twin`: A deeply nested dotted `typing.Awaitable[a[b[c[d]]]]` stays in the twin without a refusal, because `awaited_part` matches only the bare name. From twin-04. [BUG-0179](../reports/BUG-0179.md) · Linked by behavior and evidence
- [HUNT-001/U-81](../../../local/endpoint/hunts/001/remaining.md#L314) **U-81**, `testing.manifest`: A `content_type` of only spaces is served as it is, so `media_type` is `None`, where the filename guess applied before. From testing.manifest-01. [BUG-0156](../reports/BUG-0156.md) · Linked by behavior and evidence
- [HUNT-001/U-82](../../../local/endpoint/hunts/001/remaining.md#L352) **U-82**, `docs`: `endpoint/docs/guides/extending.md` does not say that the converter refuses strings, parameters and fields it would rename; only the `twin.py` docstring does. From twin-01. [DOCS-0008](../reports/DOCS-0008.md) · Linked by behavior and evidence
- [HUNT-001/U-83](../../../local/endpoint/hunts/001/remaining.md#L283) **U-83**, `operations`: `.pages` and `.items` on a bound call report `(*args: P.args, **kwargs: P.kwargs)` instead of the operation's parameters, and `typing.get_type_hints` on them raises `NameError`. From operations.blocking-01. [TYPING-0001](../reports/TYPING-0001.md) · Linked by behavior and evidence
- [HUNT-001/U-84](../../../local/endpoint/hunts/001/remaining.md#L71) **U-84**, `transports.httpx`: `Authorization` and `X-Api-Key` given as `HTTPXTransport(headers=...)` go to every origin, redirects included. A `Cookie` there no longer does. The authentication guide says credentials stay on the client's own origin and does not name this exception. From transports.sent_cookies-01. **Retested.** [SECURITY-0006](../reports/SECURITY-0006.md) · Linked by behavior and evidence
- [HUNT-001/U-85](../../../local/endpoint/hunts/001/remaining.md#L355) **U-85**, `docs`: A custom transport that wraps `HTTPXTransport` and rebuilds the `Request` field by field loses `is_foreign`, so the cookie would go out again (read from the code, not run); `docs/guides/extending.md` does not tell transport authors about the field. From transports.sent_cookies-01. [DOCS-0006](../reports/DOCS-0006.md) · Linked by behavior and evidence
- [HUNT-001/U-86](../../../local/endpoint/hunts/001/remaining.md#L328) **U-86**, `transports.checks`: A transport class whose `send` is wrapped by a `*args, **kwargs` decorator is still accepted and gives the raw `TypeError`. From transports.checks-01. [BUG-0161](../reports/BUG-0161.md) · Linked by behavior and evidence
- [HUNT-001/U-87](../../../local/endpoint/hunts/001/remaining.md#L290) **U-87**, `pagination.walk`: The `paginate` docstring says a first page named again is fetched once more before the walk stops; with a `limit` reached first it is not fetched, and if it then hands out a new token the walk carries on without an error. From pagination.walk-01. [CONTRACT-0077](../reports/CONTRACT-0077.md) · Linked by behavior and evidence
- [HUNT-001/U-88](../../../local/endpoint/hunts/001/remaining.md#L6) See 9e46a38 and remaining.md. [TEST-0114](../reports/TEST-0114.md) · Applied in 9e46a38 and regression checked
- [HUNT-001/U-89](../../../local/endpoint/hunts/001/remaining.md#L380) **U-89**, `tests`: `send_none` is guarded by one test, which uses only enum-named parameters; a mutation that ignores it for plain names passes the full suite. From params.query-01. [TEST-0109](../reports/TEST-0109.md) · Linked by behavior and evidence
- [HUNT-001/U-90](../../../local/endpoint/hunts/001/remaining.md#L133) **U-90**, `adapters`: Converting text with a lone surrogate to anything but text raises a raw `UnicodeEncodeError` from `MsgspecAdapter`. Found by `tests/test_properties.py`, which holds it as an expected failure. [BUG-0133](../reports/BUG-0133.md) · Linked by behavior and evidence
- [HUNT-001/U-91](../../../local/endpoint/hunts/001/remaining.md#L136) **U-91**, `adapters, codecs.form, messages.segments`: An integer of more than 4,300 digits raises a raw `ValueError` as a path value, in a `FormCodec` body, and when `StdlibAdapter` or `MsgspecAdapter` converts it to some types (bytes, date, an enum, a `Literal`). Found and held the same way. [BUG-0133](../reports/BUG-0133.md), [CONTRACT-0065](../reports/CONTRACT-0065.md), [CONTRACT-0075](../reports/CONTRACT-0075.md) · Linked by behavior and evidence
- [HUNT-001/U-92](../../../local/endpoint/hunts/001/remaining.md#L140) **U-92**, `adapters`: `Decimal("sNaN")` raises a raw `InvalidOperation` or `ValueError` when converted to a `Literal` (`StdlibAdapter`), an enum of numbers (`PydanticAdapter`) or `float` (`MsgspecAdapter`). Found and held the same way. [BUG-0133](../reports/BUG-0133.md), [BUG-0122](../reports/BUG-0122.md), [CONTRACT-0065](../reports/CONTRACT-0065.md) · Linked by behavior and evidence
- [HUNT-001/remaining-blocked](../../../local/endpoint/hunts/001/remaining.md#L79) **adapters.generics-03** (low): a class's own type parameter defaults are ignored. It was fixed twice, failed its check twice and was reverted in `6eff4b2`. Structs, slotted and frozen dataclasses, and dataclasses decoded by Pydantic or msgspec do not record the type they were given, so `type_argument` returned the wrong model with no error. Try next: apply only a mounted component's own default, in `fill_response`, and keep raising for instances. See [the report](modules/adapters.generics.md). [CONTRACT-0009](../reports/CONTRACT-0009.md), [CONTRACT-0061](../reports/CONTRACT-0061.md) · Reverted. Successor covers only the narrower case
- [HUNT-001/follow-up-386](../../../local/endpoint/hunts/001/remaining.md#L386) **U-45**: should `QUERY_PARAMS` be sent on pages reached through a link? The clients guide says yes; the code, the pagination guide and a docstring say no. [CONTRACT-0060](../reports/CONTRACT-0060.md) · See linked decision or verification limits
- [HUNT-001/follow-up-389](../../../local/endpoint/hunts/001/remaining.md#L389) **U-48**: a server whose relative link points at itself is now followed until `page_limit`, 1,000 requests by default. Accept it, or stop earlier? [BUG-0170](../reports/BUG-0170.md) · See linked decision or verification limits
- [HUNT-001/follow-up-391](../../../local/endpoint/hunts/001/remaining.md#L391) **twin**: a function or parameter of your own named `aiter` or `anext` is renamed with no error, and then fails when it runs. The report accepted this for functions. Refuse both instead? [BUG-0166](../reports/BUG-0166.md) · See linked decision or verification limits
- [HUNT-001/follow-up-394](../../../local/endpoint/hunts/001/remaining.md#L394) **trail check** reports one conflict at `endpoint/src/endpoint/clients/base.py:161`, against the learning on merge helpers as client methods. The line was there before the fixes. Change it, or replace the learning?  · See HUNT-002 clients.base Checked. Recheck if conditions change
- [HUNT-001/follow-up-398](../../../local/endpoint/hunts/001/remaining.md#L398) **adapters.structure-09**: you kept the `Required`/`NotRequired` code, and it is tested now. mypy and pyright both refuse the only form known to reach it in a `TypedDict`, `type R = Required[date]`. Still worth keeping? [SIMPLICITY-0001](../reports/SIMPLICITY-0001.md) · See HUNT-002 adapters.structure Checked. Recheck if conditions change
- [HUNT-001/follow-up-406](../../../local/endpoint/hunts/001/remaining.md#L406) adapters.stdlib: A timing test failed once during a mutation run. Repeat it under load  · Recheck using the condition recorded here. adapters.stdlib: A timing test failed once during a mutation run. Repeat it under load
- [HUNT-001/follow-up-408](../../../local/endpoint/hunts/001/remaining.md#L408) binding.hints: `enclosed_names` may not be needed. Search for an annotation that fails without it [TEST-0106](../reports/TEST-0106.md) · See linked decision or verification limits
- [HUNT-001/follow-up-410](../../../local/endpoint/hunts/001/remaining.md#L410) messages.async_stream: A closer that raises would hide the error that came first. Use a closer that raises. Whether HTTPX2 can really do so is the open part  · See HUNT-002 messages.async_stream Checked. Recheck if conditions change
- [HUNT-001/follow-up-413](../../../local/endpoint/hunts/001/remaining.md#L413) messages.method: `QUERY` is not repeated automatically. Read the published specification. Today's behavior is the cautious one [CONTRACT-0073](../reports/CONTRACT-0073.md) · See linked decision or verification limits
- [HUNT-001/follow-up-415](../../../local/endpoint/hunts/001/remaining.md#L415) messages.segments: `..;` is sent as it is, and Tomcat may read it as `..`. Would be serious. Needs Java and Tomcat, which are not installed here. Windows' HTTP server leaves `..;` alone [SECURITY-0005](../reports/SECURITY-0005.md) · See linked decision or verification limits
- [HUNT-001/follow-up-418](../../../local/endpoint/hunts/001/remaining.md#L418) codecs.xml_builder: Entity expansion with Expat older than 2.4.1. Would be serious. Both Pythons here carry 2.7  · Recheck using the condition recorded here. codecs.xml_builder: Entity expansion with Expat older than 2.4.1. Would be serious. Both Pythons here carry 2.7
- [HUNT-001/follow-up-420](../../../local/endpoint/hunts/001/remaining.md#L420) messages.stream: Reading after `close()` on Linux. No Linux here  · Recheck using the condition recorded here. messages.stream: Reading after `close()` on Linux. No Linux here
- [HUNT-001/follow-up-421](../../../local/endpoint/hunts/001/remaining.md#L421) transports.httpx_messages: HTTP/2 was only tried against a broken response (U-60). Run the suite's transport tests against an HTTP/2 server [DOCS-0007](../reports/DOCS-0007.md) · See linked decision or verification limits
- [HUNT-001/follow-up-423](../../../local/endpoint/hunts/001/remaining.md#L423) Tests: `test_no_header_text_breaks_reading_a_response` failed once, cause unknown. Repeat it alone [OTHER-0001](../reports/OTHER-0001.md) · See linked decision or verification limits
- [HUNT-001/follow-up-425](../../../local/endpoint/hunts/001/remaining.md#L425) messages.response-02 is fixed, but its test can only become slow (about 40 seconds) if the fix is lost. Give it a limit that fails [TEST-0107](../reports/TEST-0107.md) · See linked decision or verification limits
- [HUNT-001/adapters.base-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L7) A NaN or infinite float is sent as invalid JSON, or silently as null [BUG-0037](../reports/BUG-0037.md), [BUG-0032](../reports/BUG-0032.md), [BUG-0040](../reports/BUG-0040.md), [BUG-0017](../reports/BUG-0017.md) · revised · adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01
- [HUNT-001/adapters.base-E2](../../../local/endpoint/hunts/001/original/elsewhere.md#L8) A very deeply nested request body raises a bare `RecursionError` [BUG-0038](../reports/BUG-0038.md), [BUG-0041](../reports/BUG-0041.md), [BUG-0018](../reports/BUG-0018.md) · confirmed · adapters.pydantic-06, adapters.stdlib-02, adapters.dictionary-02
- [HUNT-001/adapters.converter-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L9) `MsgspecAdapter.convert` lets a `RecursionError` escape [BUG-0031](../reports/BUG-0031.md) · confirmed · adapters.msgspec-03
- [HUNT-001/adapters.dumping-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L10) AdapterRegistry cannot send a dataclass that holds a Pydantic model or msgspec struct [CONTRACT-0010](../reports/CONTRACT-0010.md) · confirmed · adapters.libraries-04
- [HUNT-001/adapters.dumping-E2](../../../local/endpoint/hunts/001/original/elsewhere.md#L11) PydanticAdapter drops pydantic aliases when it sends a dataclass [BUG-0035](../reports/BUG-0035.md) · revised · adapters.pydantic-02
- [HUNT-001/adapters.fields-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L12) A generic base with `*Ts` is filled with one argument [BUG-0026](../reports/BUG-0026.md) · confirmed · adapters.generics-05
- [HUNT-001/adapters.generics-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L13) A generic dataclass used bare ignores its parameter default [BUG-0022](../reports/BUG-0022.md) · confirmed · adapters.fields-04
- [HUNT-001/adapters.msgspec-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L14) `PydanticAdapter` refuses a byte order mark when a type is declared [BUG-0039](../reports/BUG-0039.md) · confirmed · made a finding, phase 6
- [HUNT-001/adapters.msgspec-E2](../../../local/endpoint/hunts/001/original/elsewhere.md#L15) `PydanticAdapter` lets `PydanticSchemaGenerationError` escape [CONTRACT-0013](../reports/CONTRACT-0013.md) · confirmed · adapters.pydantic-03
- [HUNT-001/adapters.parsing-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L16) With a response model, Pydantic and msgspec refuse a body that has a byte order mark [BUG-0033](../reports/BUG-0033.md) · confirmed · adapters.msgspec-05
- [HUNT-001/adapters.stdlib-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L17) `PydanticAdapter.encode` writes NaN and lets `RecursionError` escape [BUG-0037](../reports/BUG-0037.md), [BUG-0038](../reports/BUG-0038.md) · confirmed · adapters.pydantic-05, adapters.pydantic-06
- [HUNT-001/adapters.structure-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L18) `open_alias` does not open a `NewType` [BUG-0019](../reports/BUG-0019.md) · confirmed · adapters.fields-01
- [HUNT-001/adapters.structure-E2](../../../local/endpoint/hunts/001/original/elsewhere.md#L19) A `Decimal` read from a JSON number loses digits [CONTRACT-0012](../reports/CONTRACT-0012.md) · revised · adapters.parsing-01
- [HUNT-001/auth.base-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L20) An `apply` that is async or returns nothing fails with a raw `AttributeError` [BUG-0004](../reports/BUG-0004.md) · confirmed · clients.checks-01
- [HUNT-001/auth.none-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L21) A non-bool `auth=` or `AUTH` is accepted and counts as true [CONTRACT-0080](../reports/CONTRACT-0080.md) · rejected · rejected: type checkers refuse `NoAuth()` there, and the credential stays on the client's own site · Recheck resolution against original module proof
- [HUNT-001/auth.renewable-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L22) A blocking client accepts an async `refresh` and fails at the first 401 [BUG-0004](../reports/BUG-0004.md) · confirmed · clients.checks-01
- [HUNT-001/cache.cache-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L23) A cache that is not a cache object is accepted, or fails with a raw error [BUG-0060](../reports/BUG-0060.md) · confirmed · clients.checks-02
- [HUNT-001/codecs.base-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L24) A codec that does not return UTF-8 for a `text/` type leaks `UnicodeDecodeError` [BUG-0070](../reports/BUG-0070.md) · confirmed · engine.bodies-01
- [HUNT-001/codecs.base-E2](../../../local/endpoint/hunts/001/original/elsewhere.md#L25) `CODECS` values are not checked when the client is made [BUG-0060](../reports/BUG-0060.md) · confirmed · clients.checks-02
- [HUNT-001/codecs.base-E3](../../../local/endpoint/hunts/001/original/elsewhere.md#L26) `CSVCodec.encode` and `FormCodec.encode` leak `UnicodeEncodeError` [CONTRACT-0024](../reports/CONTRACT-0024.md), [CONTRACT-0025](../reports/CONTRACT-0025.md) · confirmed · codecs.csv_codec-05, codecs.form_codec-03
- [HUNT-001/codecs.base-E4](../../../local/endpoint/hunts/001/original/elsewhere.md#L27) `CSVCodec.decode` gives `None` for a missing cell, though every value is said to be text [BUG-0006](../reports/BUG-0006.md) · confirmed · codecs.csv_codec-02
- [HUNT-001/codecs.base-E5](../../../local/endpoint/hunts/001/original/elsewhere.md#L28) `FormCodec.decode` silently replaces bad percent-encoded bytes [BUG-0064](../reports/BUG-0064.md) · confirmed · codecs.form_codec-02
- [HUNT-001/codecs.registry-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L29) A `CODECS` key with a parameter is never matched, with no error [BUG-0055](../reports/BUG-0055.md) · confirmed · clients.base-01
- [HUNT-001/engine.renewal-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L30) A `TransportError` from `refresh` is retried and need not reach the caller [CONTRACT-0018](../reports/CONTRACT-0018.md) · confirmed · made a finding, phase 11
- [HUNT-001/errors.configuration-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L31) One fault, an adapter with no `convert()`, raises two different classes [CONTRACT-0014](../reports/CONTRACT-0014.md) · confirmed · adapters.registry-01
- [HUNT-001/errors.pagination-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L32) `PagedCall.pages` does not say a failing `next_page` raises `PaginationError` [CONTRACT-0050](../reports/CONTRACT-0050.md) · confirmed · operations.paged_call-03
- [HUNT-001/errors.request-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L33) A redirect to a bad port raises `RequestValidationError` after the request was sent [BUG-0075](../reports/BUG-0075.md) · confirmed · engine.hops-02
- [HUNT-001/errors.request-E2](../../../local/endpoint/hunts/001/original/elsewhere.md#L34) A very deeply nested JSON body raises a bare `RecursionError` [BUG-0041](../reports/BUG-0041.md), [BUG-0018](../reports/BUG-0018.md), [BUG-0038](../reports/BUG-0038.md) · confirmed · adapters.stdlib-02, adapters.dictionary-02, adapters.pydantic-06
- [HUNT-001/errors.rules-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L35) Error maps on a component or an operation are not checked [BUG-0067](../reports/BUG-0067.md), [BUG-0100](../reports/BUG-0100.md) · revised · components.base-01, operations.base-02
- [HUNT-001/errors.transport-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L36) A wrong `Content-Length` header lets a raw `h11` error escape [BUG-0114](../reports/BUG-0114.md) · confirmed · transports.httpx_messages-02
- [HUNT-001/errors.transport-E2](../../../local/endpoint/hunts/001/original/elsewhere.md#L37) A deadline that cuts short the reading of a rejected stream raises `EndpointTimeoutError` [BUG-0069](../reports/BUG-0069.md) · confirmed · engine.attempts-01
- [HUNT-001/messages.addresses-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L38) Path errors from PathTemplate show a URL's password [BUG-0093](../reports/BUG-0093.md) · confirmed · messages.template-01
- [HUNT-001/messages.async_stream-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L39) A blocking stream read after a break returns an empty body with no error [BUG-0012](../reports/BUG-0012.md) · confirmed · messages.stream-01
- [HUNT-001/messages.async_stream-E2](../../../local/endpoint/hunts/001/original/elsewhere.md#L40) A closed mock stream can still be read [BUG-0112](../reports/BUG-0112.md) · confirmed · testing.transport-01
- [HUNT-001/messages.headers-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L41) A recorded call's headers are case-sensitive, so a "not sent" assertion can pass wrongly [BUG-0110](../reports/BUG-0110.md) · confirmed · testing.router-02
- [HUNT-001/messages.lines-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L42) decode_text leaks a bare UnicodeError [BUG-0094](../reports/BUG-0094.md) · revised · messages.text-01
- [HUNT-001/messages.media-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L43) An empty `Content-Type` is not treated as unlabelled [BUG-0091](../reports/BUG-0091.md) · confirmed · made a finding, phase 4
- [HUNT-001/messages.method-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L44) A lower-case method on a declared operation is never cached or redirected [BUG-0099](../reports/BUG-0099.md) · confirmed · operations.base-01
- [HUNT-001/messages.options-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L45) `options.params` values reach the URL as their Python `repr` [BUG-0077](../reports/BUG-0077.md) · confirmed · engine.requests-01
- [HUNT-001/messages.options-E2](../../../local/endpoint/hunts/001/original/elsewhere.md#L46) A walk that follows a link drops `options.params`, while the guide says it keeps them [CONTRACT-0051](../reports/CONTRACT-0051.md) · confirmed · operations.pages-01
- [HUNT-001/messages.query-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L47) An enum member used as a parameter name is sent as `Op.GTE` [BUG-0078](../reports/BUG-0078.md) · confirmed · engine.requests-02
- [HUNT-001/messages.request-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L48) A `bytearray` or `memoryview` in a multipart tuple raises a raw `AttributeError` [BUG-0076](../reports/BUG-0076.md) · confirmed · engine.parts-01
- [HUNT-001/messages.response-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L49) `decode_text` lets a raw error out for some charsets [BUG-0094](../reports/BUG-0094.md) · revised · messages.text-01
- [HUNT-001/messages.segments-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L50) `bind` gives an unnamed `RequestValidationError` for a refused value of a fixed parameter [CONTRACT-0029](../reports/CONTRACT-0029.md) · confirmed · components.base-03
- [HUNT-001/messages.stream-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L51) A second awaited read after a failed read returns an empty body [BUG-0081](../reports/BUG-0081.md) · revised · made a finding, phase 4
- [HUNT-001/mounts.decorators-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L52) Bare `@operation.get` silently makes a function too [BUG-0095](../reports/BUG-0095.md) · confirmed · mounts.decorators-01
- [HUNT-001/operations.pages-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L53) A relative next link is resolved against the first page, not the page that gave it [BUG-0102](../reports/BUG-0102.md) · confirmed · made a finding, phase 11
- [HUNT-001/params.header-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L54) `Param.alias` docstring is false for `Header` [CONTRACT-0054](../reports/CONTRACT-0054.md) · confirmed · made a finding, phase 11
- [HUNT-001/params.location-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L55) A bare `Param()` marker raises an empty `NotImplementedError` [BUG-0105](../reports/BUG-0105.md) · confirmed · params.base-01
- [HUNT-001/params.path-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L56) `Param.encoder` docstring says it applies to each item, but a path or header encoder gets the whole collection [CONTRACT-0053](../reports/CONTRACT-0053.md) · confirmed · params.base-02
- [HUNT-001/params.query-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L57) `Query(spread=True, send_none=True)` sends the Python parameter name [BUG-0097](../reports/BUG-0097.md) · confirmed · operations.arguments-01
- [HUNT-001/params.query-E2](../../../local/endpoint/hunts/001/original/elsewhere.md#L58) Spreading `bytes` lets a raw `JSONDecodeError` escape [BUG-0098](../reports/BUG-0098.md) · confirmed · operations.arguments-02
- [HUNT-001/testing.inventory-E1](../../../local/endpoint/hunts/001/original/elsewhere.md#L59) Two mounts that differ only in fixed values count as one call [BUG-0014](../reports/BUG-0014.md) · confirmed · made a finding, phase 8
- [HUNT-001/original-35](../../../local/endpoint/hunts/001/original/unproven.md#L35) A backslash in a path value is sent as `%5C`, which some servers read as a separator [SECURITY-0005](../reports/SECURITY-0005.md) · **Proven**, U-01
- [HUNT-001/original-36](../../../local/endpoint/hunts/001/original/unproven.md#L36) `idempotency_key=""` makes a `POST` count as safe to repeat [BUG-0126](../reports/BUG-0126.md) · **Proven**, U-02
- [HUNT-001/original-37](../../../local/endpoint/hunts/001/original/unproven.md#L37) A type parameter's default written as text is not resolved [BUG-0131](../reports/BUG-0131.md) · **Proven**, U-03
- [HUNT-001/original-38](../../../local/endpoint/hunts/001/original/unproven.md#L38) A `type` alias inside a generic component is not opened [BUG-0139](../reports/BUG-0139.md) · **Proven**, U-04
- [HUNT-001/original-39](../../../local/endpoint/hunts/001/original/unproven.md#L39) Two bases that each fill one parameter are not combined [BUG-0171](../reports/BUG-0171.md) · **Proven** for one shape, U-05
- [HUNT-001/original-40](../../../local/endpoint/hunts/001/original/unproven.md#L40) An async file object passes the upload check [BUG-0149](../reports/BUG-0149.md) · **Proven**, U-06
- [HUNT-001/original-41](../../../local/endpoint/hunts/001/original/unproven.md#L41) An `AsyncClient` reused across `asyncio.run` calls may fail on renewal [DOCS-0001](../reports/DOCS-0001.md) · **Proven**, U-07, and wider than the entry says
- [HUNT-001/original-42](../../../local/endpoint/hunts/001/original/unproven.md#L42) A placeholder in a host can change which host is called [SECURITY-0011](../reports/SECURITY-0011.md) · **Proven** for a port placeholder, U-08. No credential leaves
- [HUNT-001/original-43](../../../local/endpoint/hunts/001/original/unproven.md#L43) `close()` from another thread while a loop is reading  · **Disproved** here, see below · Recheck with the stated input in supported use
- [HUNT-001/original-49](../../../local/endpoint/hunts/001/original/unproven.md#L49) An enum whose `_missing_` raises something other than `ValueError` [BUG-0123](../reports/BUG-0123.md) · Already proven by the verifier, and rerun now: a raw `KeyError` on both Pythons. No finding owns it, so it is in no plan. See U-09
- [HUNT-001/original-50](../../../local/endpoint/hunts/001/original/unproven.md#L50) A timing test failed once during a mutation run  · Repeat it under load · Recheck with the stated input in supported use
- [HUNT-001/original-51](../../../local/endpoint/hunts/001/original/unproven.md#L51) `enclosed_names` may not be needed [TEST-0106](../reports/TEST-0106.md) · Search for an annotation that fails without it · See later evidence in HUNT-002
- [HUNT-001/original-52](../../../local/endpoint/hunts/001/original/unproven.md#L52) A closer that raises would hide the error that came first  · Use a closer that raises. Whether HTTPX2 can really do so is the open part · Recheck with the stated input in supported use
- [HUNT-001/original-53](../../../local/endpoint/hunts/001/original/unproven.md#L53) `QUERY` is not repeated automatically [CONTRACT-0073](../reports/CONTRACT-0073.md) · Read the published specification. Today's behavior is the cautious one · See later evidence in HUNT-002
- [HUNT-001/original-54](../../../local/endpoint/hunts/001/original/unproven.md#L54) httpx2 2.0.0 was not tried  · An environment exists. E1 was already confirmed on 2.0.0 as transports.httpx_messages-02. Only the error causes are left · Recheck with the stated input in supported use
- [HUNT-001/original-60](../../../local/endpoint/hunts/001/original/unproven.md#L60) `..;` is sent as it is, and Tomcat may read it as `..` [SECURITY-0005](../reports/SECURITY-0005.md) · Would be serious. Needs Java and Tomcat, which are not installed here. Windows' HTTP server leaves `..;` alone · See later evidence in HUNT-002
- [HUNT-001/original-61](../../../local/endpoint/hunts/001/original/unproven.md#L61) Entity expansion with Expat older than 2.4.1  · Would be serious. Both Pythons here carry 2.7 · Recheck with the stated input in supported use
- [HUNT-001/original-62](../../../local/endpoint/hunts/001/original/unproven.md#L62) Reading after `close()` on Linux  · No Linux here · Recheck with the stated input in supported use
- [HUNT-001/original-63](../../../local/endpoint/hunts/001/original/unproven.md#L63) HTTP/2 was not run [DOCS-0007](../reports/DOCS-0007.md) · `h2` and an HTTP/2 server are not installed · See later evidence in HUNT-002
- [HUNT-001/original-69](../../../local/endpoint/hunts/001/original/unproven.md#L69) `Callable[[T], int]` and `tuple[*Ts]` stay unfilled  · No type that is decoded from JSON needs them · Recheck with the stated input in supported use
- [HUNT-001/original-70](../../../local/endpoint/hunts/001/original/unproven.md#L70) Large decimals lose digits [CONTRACT-0012](../reports/CONTRACT-0012.md) · Covered by adapters.parsing-01
- [HUNT-001/original-71](../../../local/endpoint/hunts/001/original/unproven.md#L71) Verifier's note on large decimals [CONTRACT-0012](../reports/CONTRACT-0012.md) · A pointer to the entry above, not a new concern
- [HUNT-001/original-72](../../../local/endpoint/hunts/001/original/unproven.md#L72) An API might put a placeholder key in its next links  · No such API is known, and it would fail loudly with a 401 · Recheck with the stated input in supported use
- [HUNT-001/original-73](../../../local/endpoint/hunts/001/original/unproven.md#L73) `Unpack[Ts]` and `Callable[[T], int]` are not looked into  · No response model has that shape · Recheck with the stated input in supported use
- [HUNT-001/original-74](../../../local/endpoint/hunts/001/original/unproven.md#L74) A subclass of `RequestOptions` is not seen as options  · A design choice. Nothing subclasses it · Recheck with the stated input in supported use
- [HUNT-001/original-75](../../../local/endpoint/hunts/001/original/unproven.md#L75) A blank line before the header gives a misleading message [BUG-0180](../reports/BUG-0180.md) · Already refused with an error. Only the wording is off
- [HUNT-001/original-76](../../../local/endpoint/hunts/001/original/unproven.md#L76) `punycode` or `utf-16` on a form response [BUG-0064](../reports/BUG-0064.md) · No server is known to send one, and codecs.form_codec-02 covers the charset question
- [HUNT-001/original-77](../../../local/endpoint/hunts/001/original/unproven.md#L77) How often APIs send unusual charsets with XML [BUG-0065](../reports/BUG-0065.md) · About severity only. The fault is codecs.xml_codec-01
- [HUNT-001/original-78](../../../local/endpoint/hunts/001/original/unproven.md#L78) A 303 keeps `Content-Encoding` on a request with no body [BUG-0181](../reports/BUG-0181.md) · Minor. No server was found that minds
- [HUNT-001/original-79](../../../local/endpoint/hunts/001/original/unproven.md#L79) `decode_text` lets a raw `UnicodeError` out [BUG-0094](../reports/BUG-0094.md) · Covered by messages.text-01
- [HUNT-001/original-80](../../../local/endpoint/hunts/001/original/unproven.md#L80) How many APIs send the odd `Link` forms [BUG-0011](../reports/BUG-0011.md) · About severity only. The fault is messages.response-01
- [HUNT-001/original-81](../../../local/endpoint/hunts/001/original/unproven.md#L81) Assigning to `CHUNK_SIZE` changes nothing [BUG-0182](../reports/BUG-0182.md) · A question for the owner, with no known user
