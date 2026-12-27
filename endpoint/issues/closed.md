# Closed issues

Written by issues.py. An ID without a link has no report left: this row is its record,
and `issues.py PROJECT show ID` says how to restore the report.

| Status | Count |
|---|---:|
| fixed | 449 |
| stale | 9 |
| duplicate | 0 |
| rejected | 9 |
| Total | 467 |

## Closed

| ID | Finding | Status | Outcome | Known as |
|---|---|---|---|---|
| BUG-0001 | A union does not look behind an alias, `NewType` or `Annotated` | fixed | e3321948ede0ab702730bf8ed756395cc0de8bf1 | HUNT-001/adapters.structure-01 |
| BUG-0002 | `repr` shows an API key that is used as the username | fixed | 653d3d43cfba605036f2fba46efd7a6a42a9a91a | HUNT-001/auth.basic-02 |
| BUG-0003 | `close()` while another thread uses the store crashes Python | fixed | 5ebc0084c926a3031cd13f11a1a40232fa170f72 | HUNT-001/cache.sqlite-01 |
| BUG-0004 | A coroutine function is accepted where nothing will await it | fixed | 0d58f1c5c3588f4e82348581199281aad73634e3 | HUNT-001/clients.checks-01 |
| BUG-0005 | A cell with no text form is sent as its Python `repr` | fixed | 437b1f70e772e5dd78b7ed304807c013655dfbf2 | HUNT-001/codecs.csv_codec-01 |
| BUG-0006 | A short row gives `None`, though every value is said to be text | fixed | 3fa66b2cf2f8d89a968da23dd961d15b13a5f221 | HUNT-001/codecs.csv_codec-02 |
| BUG-0007 | A list of models fails when the first one leaves out an optional field | fixed | 0715fdf08480c81a6b3731d5b1154f163f4cfac1 | HUNT-001/codecs.csv_codec-03 |
| BUG-0008 | A client's `Content-Type` header replaces the body's own type, so uploads break | fixed | 1a635deee742d69c1ce94cdf02a3c201c184e44e | HUNT-001/engine.requests-03 |
| BUG-0009 | The query of a relative path is read as part of the path | fixed | 56c95add3b51ec6f230793c031c244e342d287d5 | HUNT-001/messages.addresses-01 |
| BUG-0010 | A break out of the loop closes the stream, so the rest cannot be read | fixed | b66be875a1271af6a7bae1c3e3e024559231d468 | HUNT-001/messages.async_stream-01 |
| BUG-0011 | `links` misreads valid `Link` headers, so a page walk can stop early or go to the wrong page | fixed | bd1108ae7c39bbb57060e1ccf030cb6d3ee9529e | HUNT-001/messages.response-01 |
| BUG-0012 | A read after a break returns an empty body with no error | fixed | 5569674c340400f0c4e5bcc38c8d7bbddfbe2c61 | HUNT-001/messages.stream-01 |
| BUG-0013 | A placeholder in a declared path's query lets a value add parameters | fixed | adcccc35a0fa1b75327a1a6308764aad56ada912 | HUNT-001/messages.template-02 |
| BUG-0014 | Two mounts that differ only in fixed values count as one call | fixed | fdc76f450d012a9d7c7d6a0a8a335baf5ccab7f6 | HUNT-001/operations.base-07 |
| BUG-0015 | The mock accepts requests the real transport cannot send | fixed | 23787c218604f834cc3e84eadf992529a35e5be8 | HUNT-001/testing.router-01 |
| BUG-0016 | A client's own `params` replace the whole query of every request | fixed | 9c5dac5c947c65533c776840f31aa77a4f6a35f6 | HUNT-001/transports.httpx_messages-01 |
| BUG-0017 | A NaN or infinite float is sent as invalid JSON | fixed | fe52120b38f61375fc1667dc12dfcd355d2729b3 | HUNT-001/adapters.dictionary-01 |
| BUG-0018 | A very deeply nested request body raises a bare `RecursionError` | fixed | f52906e3ee1d5263346b44e38236f99a36253504 | HUNT-001/adapters.dictionary-02 |
| BUG-0019 | `open_alias` stops at a `NewType` | fixed | 7883f7ba692d636d4657631c88bd64ba280d6dcc | HUNT-001/adapters.fields-01 |
| BUG-0020 | Some annotations that cannot be resolved escape raw, or pass unchecked | fixed | ab454d2b085ba4190539c889612f791019199663 | HUNT-001/adapters.fields-02 |
| BUG-0021 | A `*Ts` parameter takes only its first argument | fixed | 08b18ea8dc91f306dfd96fada71e4145af751a8d | HUNT-001/adapters.fields-03 |
| BUG-0022 | A type parameter's default is ignored unless the class is subclassed | fixed | d1e33c0517ebd752ecb2975490457fbd3286fcab | HUNT-001/adapters.fields-04 |
| BUG-0023 | A type argument written as text in a base class is never resolved | fixed | c4b8457e9cc901f92121497e2475a89e16054060 | HUNT-001/adapters.generics-01 |
| BUG-0024 | A parameter passed through a generic Pydantic subclass is lost | fixed | e9cd2d610cebad2ee7fa5d6de555caf5059ae350 | HUNT-001/adapters.generics-02 |
| BUG-0025 | A default that names an earlier parameter is not filled | fixed | 3afa6512413d05c81dfba8b0ba3943ee90e1ca0d 8cf7109e570b38da9e049f36dcba00deed1ecac4 | HUNT-001/adapters.generics-04 |
| BUG-0026 | A variadic parameter shifts the arguments of those after it | fixed | ade2cd8df9f6ba6596563bccd4071e9528a74053 | HUNT-001/adapters.generics-05 |
| BUG-0027 | AdapterRegistry sends a Pydantic dataclass to StdlibAdapter, which silently drops aliased values | fixed | 9cff33a145e791279061303f9a3d4fa781619613 43bcf5ac56ecfc345ae8a75494069543a43a527b | HUNT-001/adapters.libraries-01 |
| BUG-0028 | AdapterRegistry.encode raises a bare RecursionError for a circular or deeply nested body | fixed | 8f629588d78b255e3181353c58a0c040fb49dad7 | HUNT-001/adapters.libraries-02 |
| BUG-0029 | A body that is not UTF-8 raises a bare `UnicodeDecodeError` on msgspec below 0.23 | fixed | 31b6eeca4aa33e096eea6ea7aec1bcdacba4db1e | HUNT-001/adapters.msgspec-01 |
| BUG-0030 | A type msgspec cannot build raises a raw `TypeError` or `NameError` after the request | fixed | 809a30e92165a5b51d2d046a85ab0878b460996a | HUNT-001/adapters.msgspec-02 |
| BUG-0031 | `convert` lets a `RecursionError` escape | fixed | a42ed92d1c3566ceab00193892e24a7046ae9fe8 | HUNT-001/adapters.msgspec-03 |
| BUG-0032 | A NaN or infinite float is sent as `null` | fixed | c8795fb77ec97c550b58385e4951cfe87a4c9f0f | HUNT-001/adapters.msgspec-04 |
| BUG-0033 | A body with a UTF-8 byte order mark is refused when a type is declared | fixed | 967ec134551b0c965b69e99dce8d90feea21dfd1 | HUNT-001/adapters.msgspec-05 |
| BUG-0034 | A union is validated in the order another union was first seen in | fixed | 3b16971a1a6277bd4151780f7f640659541e2ff1 | HUNT-001/adapters.pydantic-01 |
| BUG-0035 | A Pydantic dataclass is sent without its aliases | fixed | 0d1d7d706133e7623534c0ca41382371bb121583 | HUNT-001/adapters.pydantic-02 |
| BUG-0036 | Bad text inside a top-level `Json` is reported as a body that is not JSON | fixed | 40d0b4015dde6c1ca0f07e7dedd8421fe715b9de | HUNT-001/adapters.pydantic-04 |
| BUG-0037 | NaN and infinity are sent as invalid JSON | fixed | 261e60757807fe6a30d5883c3e1b4be8f5de1487 | HUNT-001/adapters.pydantic-05 |
| BUG-0038 | A very deeply nested request body raises a bare `RecursionError` | fixed | 1b20c226cb7d504df911907f2d81b8eb3124ca55 | HUNT-001/adapters.pydantic-06 |
| BUG-0039 | `PydanticAdapter` refuses a byte order mark when a type is declared | fixed | c495dd960f2460f180d7e67cb8a93096eaaa4c72 | HUNT-001/adapters.pydantic-08 |
| BUG-0040 | A NaN or infinite float is sent as invalid JSON | fixed | f60f1fd080f23f358f8854ed3e4100831c9bd45e | HUNT-001/adapters.stdlib-01 |
| BUG-0041 | A very deeply nested request body raises a bare `RecursionError` | fixed | afd03d0eddc2da8f7ad538970459faf09e6251b2 | HUNT-001/adapters.stdlib-02 |
| BUG-0042 | `NewType` and `Final` types are returned unbuilt | fixed | ef0224e9782699c654f76b028398abdfe67921eb | HUNT-001/adapters.structure-02 |
| BUG-0043 | Some containers are returned unbuilt or as the wrong type | fixed | aebd5fddf9fa25da33651624b376714c0540e7b1 | HUNT-001/adapters.structure-03 |
| BUG-0044 | Ordinary errors from `__post_init__` escape raw | fixed | a1f24ef5b74e53d14fd649b629d91a2597dfa78c | HUNT-001/adapters.structure-05 |
| BUG-0045 | A query key is sent beside a parameter of the same name | fixed | ef97f983e3b3db0c72f69578e7b3b7f1c2ff5d0c | HUNT-001/auth.api_key-01 |
| BUG-0046 | A credential that is not text is sent as something else | fixed | a52e77285db0f24d3b6686b7417dd0be057426b6 | HUNT-001/auth.basic-01 |
| BUG-0047 | `type_argument` lets a raw `AttributeError` escape for a dotted name | fixed | 5d9f09dac40019c90a9d4f623ddda7405a25d2b0 | HUNT-001/binding.generics-01 |
| BUG-0048 | On 3.14, a name not yet assigned in an enclosing function raises a bare `ValueError` | fixed | 17c456c6b23fde713bee7c9b6b6d6dc615904eb9 | HUNT-001/binding.hints-01 |
| BUG-0049 | A decorated operation is resolved in the wrapper's module | fixed | e1a52d1157b8295bf6138e975b57eb44a392bbf7 | HUNT-001/binding.hints-02 |
| BUG-0050 | The fallback forgets the function's own type parameters | fixed | 89f7f940767232dd915af2de8b6b936f0c5d1bb9 | HUNT-001/binding.hints-03 |
| BUG-0051 | On 3.14, the fallback loses types declared in the component's body | fixed | f160246f7719fb2ba300cfccfe598ec333256072 | HUNT-001/binding.hints-04 |
| BUG-0052 | A default for request options is accepted and then ignored | fixed | fd21f0130349abe95c00bb14bbac2cfaca2a8dd3 | HUNT-001/binding.resolve-01 |
| BUG-0053 | A second request-options parameter silently replaces the first | fixed | 174548274a9114fd87f40d57810f57e5bf1e7feb | HUNT-001/binding.resolve-02 |
| BUG-0054 | A failed commit leaves the transaction open and locks other processes out | fixed | a8f4b9f3dac318b4f156c785163b482988b090de | HUNT-001/cache.sqlite-02 |
| BUG-0055 | A `CODECS` key with a parameter never matches, and case can undo an override | fixed | f93214bcf999850b1b0817e090f8e7507ee02977 | HUNT-001/clients.base-01 |
| BUG-0056 | A namespace named `request` or `follow` hides the client's method | stale | Proposal 022 (ff2251d) reserves request, follow and close on both clients; un-reserving any of them fails test_the_kept_names_are_every_attribute_there_is | HUNT-001/clients.base-02 |
| BUG-0057 | `host=""` silently uses the class's `HOST` | fixed | b21d4cae83fdba15c1022c2c6003df3770b991e7 | HUNT-001/clients.base-03 |
| BUG-0058 | Client `params=` and `QUERY_PARAMS` reach the URL as their Python `repr` | fixed | 02a43ffa362dce0f06cebffc8672a11e2f038031 | HUNT-001/clients.base-04 |
| BUG-0059 | `ADAPTER` set to an instance raises a bare `TypeError` | fixed | 9ac31de7f0bf3b81556c33a617e201c7c2f47052 | HUNT-001/clients.base-05 |
| BUG-0060 | `cache=`, `retry=` and `CODECS` values are not checked | fixed | 20e8b0fdd6858f130363947c39b7960a538a9b41 | HUNT-001/clients.checks-02 |
| BUG-0061 | `check_host` accepts a bad port and stray spaces | fixed | c07d765268327f3470f5ddcc75be7039d23a5f56 | HUNT-001/clients.checks-03 |
| BUG-0062 | A column named twice silently loses its first values | fixed | 49d54285351b9cbdb9307b97ba2eb393035117c0 | HUNT-001/codecs.csv_codec-06 |
| BUG-0063 | A quote that is never closed swallows the rest of the file | fixed | 8981e7e7f1119445a84db89c18dac8bba4e2307c | HUNT-001/codecs.csv_codec-07 |
| BUG-0064 | `decode` replaces escaped bytes with U+FFFD and ignores the charset for them | fixed | 460e67e2920ebbfe8f862db4c48bdf432089d84b | HUNT-001/codecs.form_codec-02 |
| BUG-0065 | A charset Python knows but Expat does not makes a valid XML body fail | fixed | 1a114a01d553f1ca5d37a3eb6ca9ba026c76cd8c | HUNT-001/codecs.xml_codec-01 |
| BUG-0066 | Two attributes with the same local name lose one value | fixed | 5d6f609c41708ebdee88e3e88f0f39ac1ab90b2b | HUNT-001/codecs.xml_codec-02 |
| BUG-0067 | A component's `ERRORS` is not checked | fixed | 76b4f13c3a64d6ee58b8e49cdc3293248f6e8a23 | HUNT-001/components.base-01 |
| BUG-0068 | A component's `HOST` is not checked | fixed | 060642abb249f89d73da6f0337ebd026827f1aa9 | HUNT-001/components.base-02 |
| BUG-0069 | A deadline that cuts short the reading of a rejected stream raises `EndpointTimeoutError` | fixed | 4a001f22596bd8b7234bc7efe2574743ee348f3d | HUNT-001/engine.attempts-01 |
| BUG-0070 | A codec that does not write UTF-8 for a `text/` type leaks `UnicodeDecodeError` | fixed | 06dac4a5a6596f2911dcd8e60c36e8310c9ef492 | HUNT-001/engine.bodies-01 |
| BUG-0071 | After a redirect, a 304 can return the body of another URL | fixed | 877a64ffaa5937637e8625c3da697e1081345851 | HUNT-001/engine.exchange-01 |
| BUG-0072 | A 304's `Content-Type` and `Content-Length` replace those of the stored body | fixed | 0669bd0aed2913ac2c591c0d4e315e9b46ab4849 | HUNT-001/engine.exchange-02 |
| BUG-0073 | A rejected response can no longer be copied or pickled | fixed | 5cfdc3d5b6c5be63513ce58f3de481ba7e678c3b | HUNT-001/engine.failures-01 |
| BUG-0074 | A response fetched after a renewal is cached under the refused credential's key | fixed | 6ee8b0c76db74dac676152e7b8fc921f0b953896 | HUNT-001/engine.hops-01 |
| BUG-0075 | A redirect to a bad port raises `RequestValidationError` after the request was sent | fixed | a4b505c15b84137abfa4484267921b45b8d45a06 | HUNT-001/engine.hops-02 |
| BUG-0076 | A `bytearray` or `memoryview` in a multipart tuple raises a raw `AttributeError` | fixed | 7557777980b13cd7ccda84c7a582ab652928e7e4 | HUNT-001/engine.parts-01 |
| BUG-0077 | `options.params` values reach the URL as their Python `repr` | fixed | 468a15bff40e1aa23759303fb093442991d15d7f | HUNT-001/engine.requests-01 |
| BUG-0078 | An enum member used as a parameter name is sent as `Op.GTE` | fixed | ad5e428c19c07c612cf55f106da4b0fefcdf5467 | HUNT-001/engine.requests-02 |
| BUG-0079 | A malformed placeholder in a complete URL is sent as text | fixed | e2b3f0b93ad621225e61b5594e7a41678154db45 | HUNT-001/messages.addresses-02 |
| BUG-0080 | The unknown-placeholder error shows a URL's password | fixed | 64ad72e1f5f8fe2813be10e42a7e2248bb1e9228 | HUNT-001/messages.addresses-03 |
| BUG-0081 | A second awaited read after a failed read returns an empty body | fixed | 15e70aaab25154e03acb345d19eff79cba8d77b2 | HUNT-001/messages.async_stream-05 |
| BUG-0082 | A charset that does not give text leaks a raw exception from iter_lines | fixed | 666c7b50fbb8d1cad29274054780f0f290dd3f57 | HUNT-001/messages.lines-01 |
| BUG-0083 | UTF-16 or UTF-32 without a byte order mark: raw UnicodeError on 3.12, and text() reads what iter_lines refuses | fixed | 8dcc7ee367625dfd557fa611e0ccdb756c7b9529 | HUNT-001/messages.lines-02 |
| BUG-0084 | Per-call time limits are not checked | fixed | 5419f055abd735e6e65f78c8bb2b2ce1a6c10f49 | HUNT-001/messages.options-01 |
| BUG-0085 | hide_credentials shows the password of some malformed URLs | fixed | edb18bf4a6b9fdb69dd65acc5ec756acd46fb1dd | HUNT-001/messages.origins-01 |
| BUG-0086 | An enum flag is sent as its separate bits, dropped, or fails | fixed | 3f8ee37610c9b36f156f592aeb5ba0ed6daaa4b4 | HUNT-001/messages.query-01 |
| BUG-0087 | A mapping's keys are written as Python text | fixed | b501889906637041ee7b4812bb97a1c96d6feae0 | HUNT-001/messages.query-02 |
| BUG-0088 | `with_headers` drops a header whose value is `None` instead of refusing it | fixed | e7a6050fb96923f905a9da73bec16986aad9903b | HUNT-001/messages.request-02 |
| BUG-0089 | An oversized number in a date header raises `OverflowError` | fixed | 25b6827b5ef60e6e000fd697b2b6bebbd5014b28 | HUNT-001/messages.response-03 |
| BUG-0090 | `text()` lets a raw error out for some charsets | fixed | 8f86e63c35cd62e0c4ed6f560a3a750cbe280e5b | HUNT-001/messages.response-04 |
| BUG-0091 | An empty `Content-Type` is not treated as unlabelled | fixed | 6b9eccd2626d80fcf4a0b1c39946d0cc2b75ac17 | HUNT-001/messages.response-06 |
| BUG-0092 | A second read after a failed read returns an empty body | fixed | 8fc5c3b8f731728ced59fa27b34770e2e4739011 | HUNT-001/messages.stream-02 |
| BUG-0093 | Path errors show a URL's password and query | fixed | a3a60485d3f654f37793c431fec0f246a86363c6 | HUNT-001/messages.template-01 |
| BUG-0094 | `decode_text` lets a raw `UnicodeError` or `ValueError` escape | fixed | 769bcfef16f4f73606261cf71279fc0f0f11dccb | HUNT-001/messages.text-01 |
| BUG-0095 | `@namespace` without parentheses silently makes a method | fixed | b5a277c460ad9037a1c4588fbf1e978a9a1b8004 | HUNT-001/mounts.decorators-01 |
| BUG-0096 | A `type` alias of a component is called "not a Namespace or Resource" | fixed | 221aaa4f1f65aa3f25c021ba03af58517b051144 | HUNT-001/mounts.mount-02 |
| BUG-0097 | `Query(spread=True, send_none=True)` sends the Python parameter name | fixed | 68b3d08d2b5c8df235b9cbed8b736581cb444ec7 | HUNT-001/operations.arguments-01 |
| BUG-0098 | Spreading `bytes` lets a raw `JSONDecodeError` escape | fixed | 15b4b9af494bc6a54c2b6a9d8c2a4f8c48aec14b | HUNT-001/operations.arguments-02 |
| BUG-0099 | A lower-case method on a declared operation is never cached or redirected | fixed | 3277d38ac7fc86e7c8b970b7896977a7ff9aecd6 | HUNT-001/operations.base-01 |
| BUG-0100 | `errors=` on an operation is not checked | fixed | bcfd5b64e1261569e14988e347f08d17ca42f109 | HUNT-001/operations.base-02 |
| BUG-0101 | A walk sends an iterator header with the first page only | fixed | b19ffa366dd48304d29526aab29817775f970f69 5720a78798830aaf47eb565e64cc92d25cf459ad | HUNT-001/operations.base-03 |
| BUG-0102 | A relative next link is resolved against the first page, not the page that gave it | fixed | ba810727eb19eeefe39b0eccd000ca4865c6ee97 c6c5c633356e234cef02374ce16d91a3346089a5 | HUNT-001/operations.base-06 |
| BUG-0103 | A bound call reports a signature that still has `self` | fixed | c4b9d1d5a01e7a3761d693ffdf4bfa8259080673 | HUNT-001/operations.blocking-01 |
| BUG-0104 | An `items` property that fails is reported as missing, and its error is lost | fixed | e36c2f3b74ff5560d0aa7a28ed4f79dba68414a0 | HUNT-001/operations.pages-02 |
| BUG-0105 | A bare `Param` marker fails with an empty `NotImplementedError` | fixed | a4b03d6d5accc06e64c42189e8294c77deb59792 | HUNT-001/params.base-01 |
| BUG-0106 | A reading with no limit prints as `9/None requests remaining` | fixed | e2be8da6828fc1dab7bb06118c489dccc14b4c39 | HUNT-001/ratelimit.reading-01 |
| BUG-0107 | A fraction of a second is cut off, so the wait ends too early | fixed | ec0bcd8eae669e93f82aaa1c9a6d95f2abac0f77 | HUNT-001/ratelimit.reset-01 |
| BUG-0108 | Ten successes do not earn back one retry | fixed | ef6926d3a388f7e4be8a5e919609a5991723ae70 | HUNT-001/retry.budget-01 |
| BUG-0109 | A manifest's declared content type is ignored | fixed | 068eff1bd301b90c7ac34b342debb63ec1a41026 | HUNT-001/testing.manifest-01 |
| BUG-0110 | Recorded headers are case-sensitive, so a "not sent" assertion passes wrongly | fixed | a0c4d6f9b386cf536062e08ab340711745b29ede | HUNT-001/testing.router-02 |
| BUG-0111 | A route that names a host hides the scripted answer | fixed | 158334f0340c0ce814c05abcb26db697c9d431bc | HUNT-001/testing.router-03 |
| BUG-0112 | A closed mock stream can still be read | fixed | 25850e694468b08865ee77647203f10d59adf999 | HUNT-001/testing.transport-01 |
| BUG-0113 | A transport class passed instead of an instance is accepted | fixed | a15462aa0618823f4005d311a0ca2838d45382f6 | HUNT-001/transports.checks-01 |
| BUG-0114 | A wrong `Content-Length` header lets a raw `h11` error escape | fixed | 819f29eabc18b9074b48927d446db33a6546b9df | HUNT-001/transports.httpx_messages-02 |
| BUG-0115 | The refusal of a bad URL can quote part of its password | fixed | f4b38134202f52d97947625b2c2a4e5a30491fa3 | HUNT-001/transports.httpx_messages-03 |
| BUG-0116 | A server can remove a cookie the caller gave | fixed | b5ec1c9769e1e9acde598f851b79d0f5e624e3c1 | HUNT-001/transports.sent_cookies-02 |
| BUG-0117 | Strings, parameters and fields ending `_async` are silently renamed | fixed | e5e3532ed571b152d6ee73f1fa1a60d93f7d9ca1 | HUNT-001/twin-01 |
| BUG-0118 | Awaited-only library names pass through and the twin fails when run | fixed | 5c341f1448296426ce392327f96ff61e346d8369 | HUNT-001/twin-02 |
| BUG-0119 | `asyncio` under another name is not refused | fixed | 21ae0935c3295560720ed5bf9262cc496b36fdc5 | HUNT-001/twin-03 |
| BUG-0120 | `typing.Awaitable[int]` becomes `typing.int` | fixed | 22e7cd63efd7177f45931c9e0e13d2fcaa5edd65 | HUNT-001/twin-04 |
| BUG-0121 | A source with a byte order mark is refused as invalid Python | fixed | 18ef1e37dab6534cf09a314e1118ae321dad85a7 | HUNT-001/twin-05 |
| BUG-0122 | With `PydanticAdapter`, a null or odd value in an enum, validator or dataclass can let a raw Python error out | fixed | dad66617f8a6b0839eae390f712edd3fa8ecec4f | HUNT-002/adapters.pydantic-01 |
| BUG-0123 | An enum or list class that refuses a value lets a raw error out, and can break a valid response | fixed | 574a6eaeefa8b00868267c4963406cea14a231e9 | HUNT-002/adapters.structure-01 |
| BUG-0124 | With a cache, answers of "not modified" never refill the retry budget, so after an outage retries can stay switched off | fixed | 56ad28fb8c1bafa2fc08b95b7178435d11e0adb7 | HUNT-002/engine.exchange-03 |
| BUG-0125 | Setting `Content-Type` on an upload makes the API receive no files | fixed | e400edbaf4ac49667d99608fd4acf2cf8513c47d | HUNT-002/engine.requests-01 |
| BUG-0126 | An empty idempotency key makes a payment repeat with no protection | fixed | 02d6da8a041c93ea16a43f535f9d8cfb3f3484f0 | HUNT-002/messages.options-01 |
| BUG-0127 | After a redirect, a relative next link asks for the wrong address | fixed | ae23398915fb3f114d75eccbae831cfa5c743bb1 | HUNT-002/operations.base-01 |
| BUG-0128 | A walk can drop, or wrongly repeat, a header built from a one-shot iterator | fixed | 8518d1333d081c7caf8cef4ac5265af5c634d5f4 | HUNT-002/operations.pages-01 |
| BUG-0129 | A `type` alias that names itself makes a call hang for ever | fixed | 8d76baa7f3c2298d5adf891aec995796520d1937 | HUNT-002/adapters.fields-01 |
| BUG-0130 | A field typed as an ordinary `Protocol` raises a bare `TypeError` | fixed | 3de525db027067e239ef55949c15dd1ab73e28a4 | HUNT-002/adapters.fields-02 |
| BUG-0131 | A type parameter's default can leave a field as plain dictionaries, or refuse a class that never uses it | fixed | d53d57109266df47bc8826c32c4b442adeefc055 | HUNT-002/adapters.generics-01 |
| BUG-0132 | A subclass of a generic model with a `Final` or open-ended tuple field raises a bare `TypeError` | fixed | aa39889433f65f241e6b72ae486ea021b6c3794a | HUNT-002/adapters.generics-03 |
| BUG-0133 | With `MsgspecAdapter`, a value the model or msgspec refuses can let a raw Python error out | fixed | fba8be5ceb2f57f455995282631b04a7741e57c4 | HUNT-002/adapters.msgspec-01 |
| BUG-0134 | Sending a Pydantic model whose own code fails, or that could not be built, raises a raw error | fixed | ea38289c5a25d1e87d8a9ba3e23b5b1612041c70 | HUNT-002/adapters.pydantic-03 |
| BUG-0135 | A Pydantic dataclass inside a standard dataclass silently loses its aliased values | fixed | bd7ecc017fcc4259a7732d055247a1c82a24fba0 c7bb660d7e4b5c136ac4c3c362d3dbc6f5f441bd 4cc864a2374e448c2b8d12a5e905df65fbbb3a83 | HUNT-002/adapters.registry-01 |
| BUG-0136 | `StdlibAdapter` accepts items for a type that says the list is empty | fixed | acb4e6374f651bb6c82a622b84fee8e32328b756 | HUNT-002/adapters.structure-02 |
| BUG-0137 | `StdlibAdapter` refuses every valid `Flag` value, and accepts a list in its place | fixed | 89ab090a6510782627a834b16a8ff3a3b46c8218 | HUNT-002/adapters.structure-04 |
| BUG-0138 | An API key named by an enum member is sent under the wrong query name | fixed | 7f8336537d3245379c5e577b00e84a77fbcba1f3 | HUNT-002/auth.api_key-01 |
| BUG-0139 | A `type` alias declared in a generic class gives plain dictionaries instead of models | fixed | b978034eb185fbbb1a8564ce2f80eeccdbbe236a | HUNT-002/binding.generics-01 |
| BUG-0140 | With an operation named `list`, a class or alias in the component's body is replaced by the module's, or refused | fixed | 68862787b97843f13a5213d5a3a910e23ba46a1f | HUNT-002/binding.hints-01 |
| BUG-0141 | A decorated operation silently uses a class from the decorator's module | fixed | 0f101e57876df9004c8c92110127e3545b3a2d88 | HUNT-002/binding.hints-02 |
| BUG-0142 | Under `from __future__ import annotations`, an encoder defined in the class body is silently replaced by a builtin or module function of the same name | fixed | c324de08e9bb6174fd4a1acf9c4baef82695cf48 a3b00e5cb25fe8779a20810a6d608ed2cdf44956 8e92b44f68124a9d018d87e968a5cadce4b5708d 953c91e8b8790741928deb3ccfe117520e629594 | HUNT-002/binding.hints-03 |
| BUG-0143 | Calling the form codec yourself writes an enum key as `Op.GTE` | fixed | 2839087399ee9a7490bfb24b037a40a9c3c21b49 | HUNT-002/codecs.form_codec-01 |
| BUG-0144 | A component's `HOST` that a client would refuse is accepted, and fails only when called | fixed | 0d1d747d843717e3460cfead8d63b80c38002e92 | HUNT-002/components.base-01 |
| BUG-0145 | A form or job sent with its own `Content-Length` fails when the API answers with a 303 | fixed | c23c2b779bf72884461138ef7d4e21da1865bafb | HUNT-002/engine.hops-01 |
| BUG-0146 | A malformed redirect address from the server raises a bare `ValueError` | fixed | 3230fe4708edf930e0bd4e8543bd77791575accd | HUNT-002/engine.hops-02 |
| BUG-0147 | A `Host` header you set is sent on to a different server after a redirect | fixed | 3fd0e19bf43f574217c763ba097140c39e3c9745 102ac064b9e0dade4c06634094f4456d9d74f16a | HUNT-002/engine.hops-04 |
| BUG-0148 | A redirected GET that uploads from an object that can be read only once sends an empty file the second time | fixed | 1e02c7fb5bada9ee1dbe07396ac315202b02bebf 102ac064b9e0dade4c06634094f4456d9d74f16a | HUNT-002/engine.hops-05 |
| BUG-0149 | Uploading a file opened with an async library fails with a raw `TypeError` halfway through the request | fixed | c2e72c454089e42f107f36807f71aa8cfe0ccc9e | HUNT-002/engine.parts-01 |
| BUG-0150 | A streamed text body of one or two broken bytes reads as empty instead of failing | fixed | 43554f48655226eab4628a7a658b927d433d538f | HUNT-002/messages.lines-01 |
| BUG-0151 | A very long time limit fails with a raw OverflowError | fixed | 8d473ddaf2628217590ed2945cfcad54f5da2e6c | HUNT-002/messages.options-02 |
| BUG-0152 | Query parameters or a form body that contain themselves raise a raw `RecursionError` | fixed | ff944af637b069bf1652fabafc35c71f7865e88f | HUNT-002/messages.query-01 |
| BUG-0153 | Spreading very long or deeply nested bytes raises a raw Python error | fixed | 7f8da02354653c5b45e54f3c98798a88f3d43d5b | HUNT-002/operations.arguments-01 |
| BUG-0154 | A custom `Param` for the query passes `check_operations`, then every call raises an empty `AssertionError` | fixed | d9cbf287a99326f7e4a8cc32af0a9e26671d29d7 | HUNT-002/params.base-01 |
| BUG-0155 | A `Decimal` retry delay is accepted, then the first retry fails with a raw `TypeError` | fixed | 10be19a268b6a72157dc9b6ef70b38cddaf4919f | HUNT-002/retry.policy-03 |
| BUG-0156 | A manifest with a blank content type serves the response with that blank type | fixed | 0593a509c3808db98ca92d134f426317b5b4bf58 | HUNT-002/testing.manifest-01 |
| BUG-0157 | The mock accepts a wrong `Content-Length` on a file upload, which the real transport refuses | fixed | f8ae742b888eefbecd8d816e2dd96adc689f3602 | HUNT-002/testing.sendable-01 |
| BUG-0158 | The mock accepts a header named twice in different case that the real transport refuses | fixed | 93c69af7496f8188c2305342e7c2f344333d0d4f | HUNT-002/testing.sendable-02 |
| BUG-0159 | A test can pass saying a credential was not sent, when it was, by asking `headers.keys()`, `items()`, `copy()` or `pop()` | fixed | a2f967d3b2a3277d66792142e6e8382ec18465fd | HUNT-002/testing.sent_headers-01 |
| BUG-0160 | The mock transport crashes with a raw `ValueError` on a URL whose user name or password holds a bracket | fixed | 5083c28cc9e19422c42fd7651e4ef6f1ead0127f | HUNT-002/testing.transport-01 |
| BUG-0161 | A transport class with a decorated `send` is accepted, and the first call fails with a raw `TypeError` | fixed | c65c0f57268112f5fc7248f6cbaebdb19725e2c8 f790ab6088f0ce782228081bb2d14812c8a02158 c52dac5b2376f73fe48a607a48fd342cfaad1ece | HUNT-002/transports.checks-01 |
| BUG-0162 | On Python 3.14, a transport class is met with a raw `NameError` when `send` has an annotation imported for type checking only | fixed | d01f2cd8982166bff043e2bcf62605a059d4f8af | HUNT-002/transports.checks-02 |
| BUG-0163 | Over HTTP/2 a broken response raises a raw `h2` error or blames the request | fixed | d216896a3181cbe8b9bee671e3384d2c29a7ec2a b649575955eca06c96f97979c1cbbb6c4868d83c ca6616c9ffc3da8932aab60223683fc0433ee0b5 2fd14f3a1acc4144432055aff12532bc02b164d5 | HUNT-002/transports.httpx_messages-02 |
| BUG-0164 | A `Transfer-Encoding` that can never be sent is retried, and the mock accepts it | fixed | 7f2868f02c06da2727980faf35e3964267d01d12 | HUNT-002/transports.httpx_messages-03 |
| BUG-0165 | The twin is written although it cannot work, when an `asyncio` submodule is imported or `aclosing` is reached through an alias | fixed | 2769eb3966786a2a15e9dfb62c315746375f0af6 | HUNT-002/twin-01 |
| BUG-0166 | Your own function or parameter named `aiter` or `anext` is silently swapped for the builtin, sometimes giving wrong results | fixed | d335c8dc117b4694100a645b18debeeb625f357f | HUNT-002/twin-02 |
| BUG-0167 | The converter changes `bytes`, and `async with` or `async for` in a string, without warning | fixed | 54a0a0f8afe5dba119820640b9aff017de9e6653 | HUNT-002/twin-05 |
| BUG-0168 | The converter leaves `builtins.anext(...)` in the blocking copy, which then fails when it runs | fixed | 04404a66955b2bde497ca2e3cd26dde4e43af218 dba81b8bab292c3d2722f2f593e82495978a4b4a | HUNT-002/twin-06 |
| BUG-0169 | A module's own `next` or `iter` captures the call the converter writes for `anext` or `aiter` | fixed | 1f6b5afa6088b8c73b9f20bae39659c20beae228 31d97ec45d6ed13fb860850dae3ae92049c1fccb | HUNT-002/twin-07 |
| BUG-0171 | An unparameterized generic base leaves a dictionary unconverted | rejected | Expected Any for bare base per 002 adapters.generics Checked | HUNT-001/U-05 |
| BUG-0172 | A variadic type parameter default stays unresolved | rejected | A *Ts default is left open on purpose, to take any number of items | HUNT-001/U-16/residual |
| BUG-0173 | Struct and string subclass fail together | fixed | 796d4872255759cfc461b9274ef056047f49583c | HUNT-001/U-20/residual |
| BUG-0174 | Unhashable set member raises DefinitionError on old msgspec | fixed | 84ff2d72a7453c4c3b70c081f02c47c00a10631c | HUNT-001/U-21/residual |
| BUG-0175 | Non-finite Any fields become null | rejected | Documented and tested limit of newer Pydantic | HUNT-001/U-24/residual |
| BUG-0176 | One-shot Collection parameters disappear | fixed | 42ebb18bd5976783b79d267f8ece7bbbf4d2f90a | HUNT-001/U-39/residual |
| BUG-0177 | Deep Pydantic enum input raises RecursionError | fixed | 8f60f7c67b1164fcc1ee38c0ff8129ed86748982 | HUNT-001/U-43/residual |
| BUG-0178 | A lone surrogate appears in an XML error | rejected | Naming the unreadable character is normal for a decoding error | HUNT-001/U-46/residual |
| BUG-0179 | A deeply nested dotted Awaitable survives conversion | fixed | 9ae19d867809ce06c69cd5cc3031871929e9f803 | HUNT-001/U-80/residual |
| BUG-0180 | Misleading blank CSV header diagnostic | fixed | 4a3b4e16fa1f1f5103aabcbc45008a530e372e3b | HUNT-001/original-100 |
| BUG-0181 | A bodiless 303 redirect retains encoding and language | fixed | c23c2b779bf72884461138ef7d4e21da1865bafb 05e31049fa51cc4d3e232410d52a89aa8c895b55 | HUNT-001/original-101 |
| BUG-0182 | Assigning the exported chunk size has no effect | rejected | The owner chose to leave it: nothing says the exported constant can be set | HUNT-001/original-102 |
| [BUG-0183](reports/BUG-0183.md) | The `Awaitable[...]` rewrite reaches across literals and silently empties them | fixed | 9177adb5612e327bc726f59dac769bb9e45af470 | submission/ep17/twins/awaitable-spans-literals |
| [BUG-0184](reports/BUG-0184.md) | On 3.14, a member named after a type goes into a generic Pydantic model as its argument | fixed | 4a51cc25faced5f8799a3236e192a3accce4f8da | submission/ep17/binding/pydantic-generic-hidden-argument |
| [BUG-0185](reports/BUG-0185.md) | A `Host` header given to `HTTPXTransport(headers=)` is still sent to a different server after a redirect | fixed | 088d6f478731ed283f11effe6570aef60cc4f7c3 | submission/ep17/requests/transport-host-header-on-redirect |
| [BUG-0186](reports/BUG-0186.md) | The converter renames your own `.anext()` method call when a space or line break follows the dot | fixed | 38ca3f047408addf4789f5f9a84bac5f877bb09b | submission/ep17/twins/split-method-call |
| [BUG-0187](reports/BUG-0187.md) | `PydanticAdapter` sends a standard dataclass in an `Any` field by its Python names | fixed | c7be664623e2bb5d037b6d60a2ecb799776edd7e | submission/ep17/adapters/pydantic-adapter-untyped-alias |
| [BUG-0188](reports/BUG-0188.md) | A redirected GET upload whose `seek` refuses still sends an empty file, and one whose `seekable()` raises leaks that error | rejected | The owner chose to leave this as it is, as recommended. | submission/ep17/requests/upload-seek-refuses-on-redirect |
| [BUG-0189](reports/BUG-0189.md) | Over HTTP/2 a response status that is not a number raises a raw `ValueError` | fixed | 8f49217fbf63db4f71ccb861956a35596601c3e2 | submission/ep17/limits/http2-status-not-a-number |
| [BUG-0190](reports/BUG-0190.md) | Over HTTP/2 a header with an empty name raises a raw `IndexError` | fixed | fc02e5fcf073a41de1e8c6d1a414c1285ebc4286 | submission/ep17/limits/http2-empty-header-name |
| [BUG-0191](reports/BUG-0191.md) | Over HTTP/2 threads sharing a client get a raw `KeyError`, or a valid request blamed | fixed | b7a95982bbb430de350f84ea71cc1107ea9d7bf3 | submission/ep17/limits/http2-threads-share-a-connection |
| [BUG-0192](reports/BUG-0192.md) | A one-shot Collection query argument is sent on the first page only | fixed | 91fdcd936c0a35a345ad0f61179a17ab7c352cb4 | submission/ep17-paged-one-shot |
| [BUG-0193](reports/BUG-0193.md) | `StdlibAdapter` accepts items for a `*Ts` model named with no types, `Row[()]` | fixed | f42cf033918f0b674d975cb89eeeeae72a888394 739e963b9c95a96d03af048ce8ee210433f0d7b5 | submission/ep17-variadic-none |
| [BUG-0194](reports/BUG-0194.md) | A class body that calls your own `anext` or `aiter` method is converted to call the builtin | fixed | 6399b63437403511a263226664a09e3de9b8b448 | submission/ep17-twin-class-body-anext-method |
| [BUG-0195](reports/BUG-0195.md) | `typing . Awaitable[int]` with a space after the dot becomes `typing . int` | fixed | 4461dfbc7fa753a024f2d22894440312c9a9fbe7 | submission/ep17-twin-spaced-dot-awaitable |
| [BUG-0196](reports/BUG-0196.md) | A method made global by its class body is not counted as the module's own `next` or `anext` | fixed | d57862171ac4dcfe3ec20ec33e6d8900ea8155a4 310116e82d14b57fef29ccf288bff333779d3844 | submission/ep17-twin-global |
| [BUG-0197](reports/BUG-0197.md) | The converter writes invalid Python where a name and its `_async` form meet a `global` statement | fixed | 450b2ba67857165fe78bfafaffc10ab382eadac4 | submission/ep17-twin-async-name-meets-global, submission/ep17-twin-async-global |
| [BUG-0198](reports/BUG-0198.md) | The converter merges a variable with its `_async` form, and the copy returns another value | fixed | ec9101a6412dda26a849a5bf6a1141b09b67fdf5 | submission/ep17-twin-name-merges-with-its-async-form, submission/ep17-twin-merge |
| [BUG-0199](reports/BUG-0199.md) | A complete response whose body does not decompress is a lost connection, and is retried | fixed | 702e7b45263cdeabdda25b451e56534cc425a689 | submission/scrydex-rewrite-undecodable-body-retried |
| [BUG-0200](reports/BUG-0200.md) | A CSV header with two unnamed columns silently loses values | fixed | 4bda95a92b1c0029e32b41a0b4d953b5fc6d1ac5 | submission/csv-codec-unnamed-columns |
| [BUG-0201](reports/BUG-0201.md) | With a cache, a `bytes` query value fails the call with a raw `TypeError` | fixed | 5db59fa0e1182c8492763ba20e4be7cae19b0f19 | submission/refactor-review-01/B1 |
| [BUG-0202](reports/BUG-0202.md) | A page limit of 0 or less still yields a page, then says it stopped after 0 pages | fixed | aa03261abba9f17b974edf576246a6b4f4fcfdb7 | submission/refactor-review-01/B6 |
| [BUG-0203](reports/BUG-0203.md) | `type_argument` leaves a model named as text inside another type, as in `list["Card"]`, unresolved | fixed | e3b856d98025f3c8dc03eb195d531c64c35f3d64 | submission/refactor-review-01/B7 |
| [BUG-0204](reports/BUG-0204.md) | A `RuntimeError` from a Pydantic model's own code escapes `PydanticAdapter.encode` raw | fixed | 3846074db1d94b4e84c426e3e0d3ed83ce114c09 | submission/refactor-review-01/B8 |
| [BUG-0205](reports/BUG-0205.md) | `type_argument` drops the metadata of a target written as text, as in `"Annotated[User, ...]"` | fixed | dad3762bb560a629d6f7368a9f85ef9ec4ef6d2f | submission/refactor-review-01/B7a |
| [BUG-0206](reports/BUG-0206.md) | A `RuntimeError` from a model's own code while decoding escapes every adapter raw | fixed | d86d61de48589adc1741c53815631d13e3662782 | submission/refactor-review-01/DECODE |
| [BUG-0207](reports/BUG-0207.md) | A response that trickles in outlasts the call's deadline, and the call succeeds | fixed | b7a95982bbb430de350f84ea71cc1107ea9d7bf3 | submission/refactor-review-01/B10a |
| [BUG-0208](reports/BUG-0208.md) | A list or dataclass under `Any` is said not to fit it, so a generic union member can be named wrongly | fixed | 5a55ef52318ffb661fb534fd0ed1885e85cd5c0f | submission/refactor-review-02/N1 |
| [BUG-0209](reports/BUG-0209.md) | The `repr` of a client whose settings were refused raises `AttributeError` | fixed | 900e3c61cd1ea77b1154241ca900299937961aa6 | submission/refactor-review-02/N3 |
| COMPATIBILITY-0001 | On the oldest supported msgspec, sending an enum of floats raises a raw `EncodeError` | fixed | a993c1dbcf50d58629eaa236c7f4e103dfb2f164 | HUNT-002/adapters.msgspec-02 |
| COMPATIBILITY-0002 | On the oldest supported msgspec, a huge whole number for a `float` field raises a raw `SystemError` | fixed | a1dd6161accee5e32da3edab898d06c4cdc40ec0 | HUNT-002/adapters.msgspec-04 |
| CONCURRENCY-0001 | A cache entry stored at the moment its old one expires can be deleted with it | fixed | e9dcaf846d00915021f727b586ff68b0d502e6b8 | HUNT-002/cache.sqlite-01 |
| CONTRACT-0001 | Mapping keys are never built | fixed | 07205e81a4a0e1c1bdcafca34438a45a33ecde51 | HUNT-001/adapters.structure-04 |
| CONTRACT-0002 | The class docstring says Rails reads `parent[0]` as a list, and it does not | fixed | 17a51a5212b5d5250e7de7ab5ef7dda780c1612c | HUNT-001/codecs.form_codec-01 |
| CONTRACT-0003 | A model's `bytes` field in a multipart body is not sent as a file | fixed | 47d4e64ad0f2853136f2fa0311ac2040386d7f47 | HUNT-001/engine.bodies-02 |
| CONTRACT-0004 | Pyright on Python 3.13 and later rejects `.items()` on a `Result[Page]` listing | fixed | 198455ca9b7ecc421cf2eaccc82f022e4c2d7697 | HUNT-001/operations.paged_call-01 |
| CONTRACT-0005 | `Body(FORM_MEDIA)` silently sends JSON | fixed | 422fc166bc15cd27ec0f63b22c4460079c791bb5 | HUNT-001/params.body-01 |
| CONTRACT-0006 | Cookies given to a transport go to every host, links and redirects included | fixed | ac2c9ccf54c5a2ca3f5c3f6901af1c2f24cb2787 | HUNT-001/transports.sent_cookies-01 |
| CONTRACT-0007 | `convert` promises text is read as the declared scalar, and two shipped adapters do not do it | fixed | 4b00182959e2de1bb641c829ed818e366b6a2655 | HUNT-001/adapters.converter-01 |
| CONTRACT-0008 | A PydanticAdapter client is told that StdlibAdapter cannot write the value | fixed | 89bcef3585eb3f0ee4191097cdcad180034e2630 | HUNT-001/adapters.dumping-01 |
| [CONTRACT-0009](reports/CONTRACT-0009.md) | A class's own parameter defaults are ignored | stale | A component mounted bare now uses its own type parameter's default. type_argument refusing a bare instance is deliberate, as a default would be a guess. | HUNT-001/adapters.generics-03 |
| CONTRACT-0010 | The advice tells a registry user to use the registry | fixed | 62661a52606b6137d3e8a9595e8cf0c31eb291f7 | HUNT-001/adapters.libraries-04 |
| CONTRACT-0011 | The models guide says a dataclass field holding `None` is omitted | fixed | 1bd6d8bdf550978297dc68deee1195e8ec117444 | HUNT-001/adapters.msgspec-08 |
| CONTRACT-0012 | A long `Decimal` sent as a JSON number is rounded, and no page says so | fixed | 5d052a8459d2fcecdc1ab6013dc6be6e74871fb4 | HUNT-001/adapters.parsing-01 |
| CONTRACT-0013 | A type Pydantic cannot build raises a raw Pydantic error | fixed | a37931e20b83646c3c35361edf28dfeef3f35617 | HUNT-001/adapters.pydantic-03 |
| CONTRACT-0014 | An adapter with no `convert()` raises the wrong error class in the registry | fixed | 8cdf14690b2abf671095a6c6ae96ba7c13ca9cdf | HUNT-001/adapters.registry-01 |
| CONTRACT-0015 | A body that mixes libraries raises `DefinitionError` naming `<class 'list'>` | fixed | bcd9b80f5b21717359345727c203e603e1fd0749 | HUNT-001/adapters.registry-02 |
| CONTRACT-0016 | Construction errors are not documented | fixed | 6214a2c99b79a1dda977404086e473d82c633db3 | HUNT-001/auth.api_key-02 |
| CONTRACT-0017 | The docstring offers `NoAuth` for operations, where it sends the credential | fixed | 71ad92e09aceef978b15d75f410bbb8eedfb88a3 | HUNT-001/auth.none-01 |
| CONTRACT-0018 | A `TransportError` from `refresh` is retried and need not reach the caller | fixed | 61b6ae928b2be380c0ff4311b69547ed0e87ab5f | HUNT-001/auth.renewable-01 |
| CONTRACT-0019 | The two-marker error does not name the operation or parameter | fixed | 2c74252c016280b117a3f4dc8027385f92288917 | HUNT-001/binding.resolve-03 |
| CONTRACT-0020 | The inference rule is pointed to in the wrong place and misstated | fixed | ced32d8b458c48a9285b1e165027f19b52b38402 | HUNT-001/binding.resolve-04 |
| CONTRACT-0021 | The protocol does not say what `ttl=None` means, the only value the client passes | fixed | a4ec33e1540b0942f7c359533d8ffd1d02ff5e8a | HUNT-001/cache.cache-01 |
| CONTRACT-0022 | `Codec.encode` does not say a `text/` codec must return UTF-8 | fixed | ea5d6e97de17fc90f8ea3d4e4538aba104813229 | HUNT-001/codecs.base-01 |
| CONTRACT-0023 | A body that is not a list gives a confusing error, or an empty body | fixed | 8f3b6e58023f92f04525ee66099abc0948b4b35b | HUNT-001/codecs.csv_codec-04 |
| CONTRACT-0024 | A lone surrogate escapes as `UnicodeEncodeError` | fixed | 23fe3450a35342e9f8263ebeef78e0f53260ab2b | HUNT-001/codecs.csv_codec-05 |
| CONTRACT-0025 | `encode` lets `UnicodeEncodeError` out | fixed | ffe526df9e660980236e3a87426697c49adac1f9 | HUNT-001/codecs.form_codec-03 |
| CONTRACT-0026 | `encode` refuses a mapping and says it must be a mapping | fixed | 4dc6fc8ca01b7b17cc83174dca6499d83f3ed560 | HUNT-001/codecs.form_codec-04 |
| CONTRACT-0027 | The `doctype` docstring says entities are not expanded, but they are | fixed | fc935dada5b9e03f55ccf8c7256e70108bdc075b | HUNT-001/codecs.xml_builder-01 |
| CONTRACT-0028 | `lists="entry"` is accepted and does nothing | fixed | 8d01da64464d6095d102c387e7de02bec79d6df9 | HUNT-001/codecs.xml_codec-04 |
| CONTRACT-0029 | `bind` gives an unnamed error for a refused value of a fixed name | fixed | 1fccb2050c1414a6f4c99b8c830ce03c54daec0b | HUNT-001/components.base-03 |
| CONTRACT-0030 | `on_request` is also called for the resend after a renewal | fixed | 22afdadf915dad030de740004b5861b498660764 | HUNT-001/engine.observers-01 |
| CONTRACT-0031 | `DefinitionError` docstring leaves out the `bind` errors | fixed | 9e49d54942feb248e7235d8f89f95d8110f9ea9d | HUNT-001/errors.configuration-01 |
| CONTRACT-0032 | `RequestError` says it covers sending, but a failed send is not one | fixed | f49d3d6c023fe21f58240787561244557c59cea0 | HUNT-001/errors.request-01 |
| CONTRACT-0033 | `ResponseValidationError` docstring leaves out `unwrap` failures | fixed | ee98289c5e6fcb29826febfd960f715e63437c7a | HUNT-001/errors.response-01 |
| CONTRACT-0034 | `TransportError` docstring says no response arrived and the cause is always kept | fixed | cab07150b15043076ffde1ac68233f84388da6a9 | HUNT-001/errors.transport-01 |
| CONTRACT-0035 | The docstring leaves out DefinitionError | fixed | 509513fb3c131eb1764dcb1a75cf3a34ad4666ce | HUNT-001/messages.addresses-04 |
| CONTRACT-0036 | `idempotency_key` docstring says `None` always generates a key | fixed | 31e21f8f96efddd5f272cbb02e2113233c4c8198 | HUNT-001/messages.options-02 |
| CONTRACT-0037 | Nothing says that `style` is ignored inside a mapping | fixed | 6728d8c2e18bf92b6a5ec27fb33a58766b4546c2 | HUNT-001/messages.query-04 |
| CONTRACT-0038 | `Request.url` can hold a query, and its docstring says it never does | fixed | 1b5d427565ccd2a148a9b454f9bcbbcd7ff332d4 | HUNT-001/messages.request-01 |
| CONTRACT-0039 | `is_idempotent` says it covers the whole request, but reads only the method | fixed | e6989e4f704214b59c8b227ea2cfbe4db9dd5401 | HUNT-001/messages.request-03 |
| CONTRACT-0040 | `Request.timeout` does not say it may be infinite | fixed | 349038f088322f9b24d7687ad1d53ab3c1e566a0 | HUNT-001/messages.request-04 |
| CONTRACT-0041 | Two docstrings name things that are not there | fixed | a2621e2f92d00745b444d5898baebb17d3a2fc7a | HUNT-001/messages.request-05 |
| CONTRACT-0042 | `same_segment` calls values alike that are written differently | fixed | 874683d1730d693fd54db2690802397a0faf0306 | HUNT-001/messages.segments-01 |
| CONTRACT-0043 | A refused value for a fixed parameter does not name the parameter | fixed | 08f67fd3fa486cd3e78812889ca4814de978cd64 | HUNT-001/messages.segments-02 |
| CONTRACT-0044 | The public `closed` attribute is not documented | fixed | 77ade466e1842990709ae630084eb001df3f495b | HUNT-001/messages.stream-08 |
| CONTRACT-0045 | A template built directly has no placeholders | fixed | 4f6533514f2a686bff29f7d20d3421772e81f31d | HUNT-001/messages.template-03 |
| CONTRACT-0046 | The module docstring says a template is parsed only once | fixed | ab6e2e4a9023b6a82b7701993e92ef32eccc36c9 | HUNT-001/messages.template-04 |
| CONTRACT-0047 | PARAM_PATTERN's docstring promises Python identifiers | fixed | e6537cf2276e327d8b045de074dde07d2dd6fb50 | HUNT-001/messages.template-05 |
| CONTRACT-0048 | A malformed mount path is not refused until first use | fixed | c13815fe0a9c9a4b75bc1f659b47665daca0bba6 | HUNT-001/mounts.mount-01 |
| CONTRACT-0049 | `.items()` is rejected for a page annotated `\| None` | fixed | 34bd00c5149f65655d9428cbb203f2ff34c35805 | HUNT-001/operations.paged_call-02 |
| CONTRACT-0050 | `pages` does not say a failing `next_page` raises `PaginationError` | fixed | fb9e64919ae00a03add75dfdff1a3bf5a16d0335 | HUNT-001/operations.paged_call-03 |
| CONTRACT-0051 | A walk that follows a link drops `options.params`, and the guide says it keeps them | fixed | c6782021b2d6101e4c44f60fa96f06c6120e900a | HUNT-001/operations.pages-01 |
| CONTRACT-0052 | The docstring does not say that a link back to `first` fetches it again | fixed | be88314cab6098337c9ca1be574ed28170e84009 | HUNT-001/pagination.walk-01 |
| CONTRACT-0053 | `encoder` is documented as per item, but `Path` and `Header` pass it the whole value | fixed | 3d83d098d06b12b6c84e633d767c55f5f3a401df | HUNT-001/params.base-02 |
| CONTRACT-0054 | `Param.alias` docstring is false for `Header` | fixed | 1e7805f4672c5e5fa1393c0c8fa870262ebc43c5 | HUNT-001/params.base-03 |
| CONTRACT-0055 | Docstring says multipart sends the value "as files" | fixed | 65dfdf86b08f2c998589445fc8a3c7170b7cf99f | HUNT-001/params.body-02 |
| CONTRACT-0056 | `should_retry` returning False does not stop a rate limit read from another status | fixed | 1e8bb7c6942ae4afe98da62a66d62e5b8a1a77ee | HUNT-001/retry.policy-01 |
| CONTRACT-0057 | `statuses` is missing from the class docstring | fixed | 6d6405091ae4daef6e970cd27b876169f27b11a8 | HUNT-001/retry.policy-02 |
| CONTRACT-0058 | A fallback's response carries no request | fixed | a4fb41b8e961a2ee7b9ad8b1558e461642749d39 | HUNT-001/testing.router-04 |
| CONTRACT-0059 | A transport that made and closed its own client says to lend it an open one | fixed | 1337539e95b13632dce66a8ca32e12dba7ecc529 | HUNT-001/transports.httpx_messages-04 |
| CONTRACT-0060 | Pages reached through a next link are sent without the client's query parameters | fixed | 7c4bdd6e1a250083b0e30e0ce64f1244e90e74e0 | HUNT-002/operations.pages-02 |
| CONTRACT-0061 | A component mounted as it is does not use its own default model | fixed | 67d626f1f0687f84c077274a94b7a1151256683a | HUNT-002/adapters.generics-02 |
| CONTRACT-0062 | With `MsgspecAdapter`, a typing mistake in a model's annotation raises a raw `SyntaxError` | fixed | 925596b612bbe638dc4fd0cd42c7ac9392d7a628 | HUNT-002/adapters.msgspec-03 |
| CONTRACT-0063 | `MsgspecAdapter` reports some types it cannot build as a raw error or a bad response | fixed | bcc0e05c62af8244cfb7f892d25e43b891ed47d9 | HUNT-002/adapters.msgspec-05 |
| CONTRACT-0064 | With `PydanticAdapter`, a type that cannot be built can let a raw Python error out | fixed | 9c75bc1e86cde5a9c42ad3075c819110d07c08f7 20fb39f722e703e191902de360fa92e330d86b0c | HUNT-002/adapters.pydantic-02 |
| CONTRACT-0065 | `StdlibAdapter` lets a raw error out for a number of over 4,300 digits or a signalling NaN | fixed | 7689c395b33176664565c42d911535bede3f5aa9 | HUNT-002/adapters.stdlib-01 |
| CONTRACT-0066 | `StdlibAdapter` returns a plain `dict` for `Counter`, `OrderedDict` and `defaultdict`, and leaves a `Counter`'s keys as text | fixed | 9600086f8c330190361180ee6fd73db5b926a5a4 | HUNT-002/adapters.structure-03 |
| CONTRACT-0067 | A timeout while renewing a token is reported as the call's deadline | fixed | 5335c67b1f3ffd4118de30f91a0af4ffaf7e7901 | HUNT-002/auth.renewable-01 |
| CONTRACT-0068 | `type_argument` returns `Ts` itself instead of raising when nothing filled it | fixed | d334ff8b2324f14d1442df2a15c12171c752427e | HUNT-002/binding.generics-02 |
| CONTRACT-0069 | A generic class whose default is another of its own parameters is not understood | fixed | 0588c393bf4a05f8850bd1640d9ff18572ec522a 07e5f67561af1410c7f8e726ceef1186262918c2 | HUNT-002/binding.generics-03 |
| CONTRACT-0070 | Declaring an operation from a `functools.partial` fails with an unclear `AttributeError` | fixed | d468624687a790b7457b9d1b387ddf1bcf8f538a | HUNT-002/binding.plan-01 |
| CONTRACT-0071 | A client refuses a `Fraction` or `Decimal` time limit that a single call accepts | fixed | 54b100977c8b2a441f2415d76b3dbf9f10a94db7 | HUNT-002/clients.checks-01 |
| CONTRACT-0072 | A redirect to an address that is not valid is reported as a mistake in the caller's request | fixed | 570d3e9096850962407838a2b30ef6ba7acc2406 | HUNT-002/engine.hops-03 |
| CONTRACT-0073 | A QUERY call is not retried, though its standard says it is safe to repeat | fixed | ed06f64b14ee4145a788eb851d49fdf8ff2172eb | HUNT-002/messages.method-01 |
| CONTRACT-0074 | A time limit that is an enormous number or a deeply nested list fails with a raw Python error | fixed | 8ba910b45ccd5a6b8949a61f2d6c9cc60cc77d35 eff1bc1b3c7924c8001586f463a6bfa3a85350bc | HUNT-002/messages.options-03 |
| CONTRACT-0075 | A number of over 4,300 digits in a query, path or form raises a raw `ValueError` | fixed | 03ed7c49be34748938df5dfe83e21be8cce180a9 8424de8f10d06789ed0f226746b03a1fa30f562c d50ec471efbb2fa9de0577a44bdc3ffacebf36e2 | HUNT-002/messages.query-02 |
| CONTRACT-0076 | A mount that fixes a value to `None` over one already set raises the wrong kind of error | fixed | 278f50dccfb25191f990716301b2396a74531ff1 | HUNT-002/mounts.declared-01 |
| CONTRACT-0077 | The `paginate` docstring promises a stop that does not always come | fixed | e1d360c33bfc5b33e1f4166215b5c77d1c400021 | HUNT-002/pagination.walk-01 |
| CONTRACT-0078 | A retry setting with an enormous number fails with a raw Python error | fixed | 6bcf514f6369ad055aaab0debd03f750de1aab05 | HUNT-002/retry.policy-02 |
| CONTRACT-0079 | A `Decimal` or `Fraction` timeout works for one call but crashes when given to the transport | fixed | 7849258fc76cf9dd24604dfd3a1271e0cf909744 | HUNT-002/transports.httpx-03 |
| CONTRACT-0080 | A non-bool `auth=` or `AUTH` is accepted and counts as true | rejected | the behavior is real, but both names are typed `bool \| None` and `mypy --strict` refuses `NoAuth()` in both places (run). The credential goes only to the client's own origin. auth.none-01 removes the one text that invited it, so the rejections in operations.base and components.base are right | HUNT-001/auth.none-E1 |
| [CONTRACT-0081](reports/CONTRACT-0081.md) | With `PydanticAdapter` or `MsgspecAdapter`, a standard `Reference[Species]` forgets what it leads to | fixed | 95ddfcff241c4bd7fc7814a79146d0ec0bc76e39 | submission/ep17/adapters/standard-reference-forgets-argument |
| [CONTRACT-0082](reports/CONTRACT-0082.md) | A transport takes `inf`, NaN or a negative timeout, and the blocking one then fails with a raw error | fixed | 155ff1a9204681d42725cd80b7eb393982b692e3 | submission/ep17/sessions/transport-timeout-unchecked |
| [CONTRACT-0083](reports/CONTRACT-0083.md) | Python 3.12 fails with a raw `AttributeError` for an operation or mount on a builtin | fixed | faa165fd3d0713f6417ed6d1d90d82241de3fe3d | submission/ep17/generics/builtin-declaration-without-annotations |
| [CONTRACT-0084](reports/CONTRACT-0084.md) | `type_argument` returns a type that still names an unfilled `*Ts` | fixed | 668f782665ab8ffea41f73cfd4e2814edca25ad5 | submission/ep17/generics/type-argument-nested-variadic |
| [CONTRACT-0085](reports/CONTRACT-0085.md) | A mount on an operation or a property fails with a raw `AttributeError` or `TypeError` | fixed | 067d67ff20f655b83a3f6e2163ce6a188b5225f2 | submission/ep17-mount-on-property-or-operation |
| [CONTRACT-0086](reports/CONTRACT-0086.md) | `type_argument` refuses `Row[*tuple[int]]`, which names exactly one type | rejected | The owner chose to leave this as it is, as recommended. | submission/ep17-type-argument-one-item-tuple |
| [CONTRACT-0087](reports/CONTRACT-0087.md) | A client cannot undo an inherited `ERRORS` entry with `None`, though a component and an operation can | fixed | b8348bf82f2c2b3592063dc966a1bdff10c85dd2 | submission/refactor-review-01/B4 |
| [CONTRACT-0088](reports/CONTRACT-0088.md) | No client hook reports a request that got no response, such as a timeout | fixed | b7a95982bbb430de350f84ea71cc1107ea9d7bf3 | submission/refactor-review-01/B10b |
| DOCS-0001 | An AsyncClient used in a second `asyncio.run` fails, and no guide says so | fixed | 93a4be4b1163c2f67822ad2718d5ebfb27c14408 | HUNT-002/clients.base-01 |
| DOCS-0002 | `url_for` does not say that it raises for a malformed path or a closed client | fixed | 419574689d0c69352248f536a8d15d86b641416d c900bea399e882eb7975273b115afd47494bc44b | HUNT-002/clients.base-02 |
| DOCS-0003 | The `ConfigurationError` description leaves out an adapter that has no `convert()` | fixed | b5bae97b9385204cc0b12800d952fda6c1571dea | HUNT-002/errors.configuration-01 |
| DOCS-0004 | The docs say a `RequestValidationError` never leaves the process, but for a wrong `Content-Length` the server has already had the request | fixed | d4936a64734f667596a5d07c7b449b5da54c95f3 | HUNT-002/errors.request-01 |
| DOCS-0005 | The reliability guide does not say a "no" can be overridden for rate limits | fixed | ef0521e0fbc489b97c8d2eea609b653e0ed8e268 | HUNT-002/retry.policy-01 |
| DOCS-0006 | The guide does not tell transport authors to keep `is_foreign`, so a wrapper can send cookies to other hosts | fixed | d1a5273bcd810b8da47718eadcabda3c91cb3e74 | HUNT-002/transports.httpx-02 |
| DOCS-0007 | Over HTTP/2, a wrong `Content-Length` gives a different error than documented | fixed | 7494751f8af69bc150126af3890ae0c6ac88156c a591f8908b52b757be12e780c4bf91e14e37c29a | HUNT-002/transports.httpx_messages-04 |
| DOCS-0008 | The guide does not say the converter refuses strings, parameters and fields it would rename | fixed | a744ddae53ece267afe7f4eb5ffbe502c76aca16 | HUNT-002/twin-04 |
| OTHER-0001 | A pause on a busy machine makes the generated-input tests fail at random | fixed | 8e9ff3d3b4b188090e16444026943a1dfe3b7f9e | HUNT-002/messages.response-02 |
| PERFORMANCE-0001 | Nested tagged unions take exponential time on valid data | fixed | 69cf88c0fbe33e564487cc51938d900dab9d2c08 | HUNT-001/adapters.structure-06 |
| PERFORMANCE-0002 | Every object fills every field's type, even for a class with no parameters | fixed | afdb6719171ac24742a87c80f896946903afc087 | HUNT-001/adapters.fields-05 |
| PERFORMANCE-0003 | Choosing the library for a body costs ten times as much as writing it | fixed | a23dc8bca1259940e155e090fe2f1e8b3bb61fb9 | HUNT-001/adapters.libraries-03 |
| PERFORMANCE-0004 | Plain scalars go through the whole type dispatch | fixed | 547553ff0e7cecd44744b6210ab19c548c57c59e | HUNT-001/adapters.structure-07 |
| PERFORMANCE-0005 | Every element's full text is joined, then usually thrown away | fixed | fb2a79b2c54683cbcfa9c8603ff6324db29c6681 | HUNT-001/codecs.xml_codec-03 |
| PERFORMANCE-0006 | A hostile `Link` header makes `links` take seconds | fixed | bd1108ae7c39bbb57060e1ccf030cb6d3ee9529e d98386018a370681d86e64263b5f85f47688455c | HUNT-001/messages.response-02 |
| PERFORMANCE-0007 | Every cached GET parses JSON and decodes Base64 for the entire stored body | fixed | 1555bd39413bce4cf9107d287057c16483ef0729 | submission/HUNT-003/engine.entries-01 |
| PERFORMANCE-0008 | RequestOptions walks every string parameter as a possible nested iterator | fixed | 1363f0a9e6ab17f1033583b5a76a7fb62cfb2a87 | submission/HUNT-003/messages.query-01 |
| PERFORMANCE-0009 | PathTemplate.parse scans the full placeholder list for every name | fixed | 198816a229d0d289aa99467b7e7ccfe2f21d8bbf | submission/HUNT-003/messages.template-01 |
| PERFORMANCE-0010 | StdlibAdapter walks every item even when the response needs only a shallow copy | fixed | 64145bb31b34da95df4406f7f9153d6f5ace5b45 | submission/HUNT-003/adapters.structure-pass-01 |
| PERFORMANCE-0011 | Client.url_for reparses the fixed root path on every imperative request | fixed | f0d0d8091e8a62da0491b7ad5b6564ab37304fc2 | submission/HUNT-003/clients.base-01 |
| PERFORMANCE-0012 | Reading streamed lines builds temporary lists even when a chunk completes no line | fixed | d4960aaacccc4a03452cfe338528da678f08b2da | submission/HUNT-004/messages.lines-01 |
| PERFORMANCE-0013 | Request construction rebuilds headers for empty overrides and looks up multipart metadata on GET | fixed | b7373a9be956d8f47d9e69a2edfe2893e4654746 | submission/HUNT-004/engine.requests-01 |
| PERFORMANCE-0014 | AdapterRegistry repeats model library detection for every object of the same class | fixed | 97cad22cb0a019acd3fc67bd656aefc854bf30cd | submission/HUNT-004/adapters.libraries-01 |
| PERFORMANCE-0015 | Binding wide operations scans every accepted name for each keyword | fixed | 4847a3780b9dd69fb5b88ce538367cb066afce2d | submission/HUNT-004/binding.plan-01 |
| PERFORMANCE-0016 | CSV encoding sends every plain string cell through scalar conversion | fixed | 9a0df5e6b1139c9652fea34969523c0538b3c693 | submission/HUNT-004/codecs.csv_codec-01 |
| PERFORMANCE-0017 | StdlibAdapter resolves the same dataclass and field types for every row in a list | fixed | 890c1568e04ea6745b8a2fcc7d9ad53597b6108e | submission/HUNT-004/adapters.structure-01 |
| PERFORMANCE-0018 | A literal request path is parsed and rendered as a template on each call | fixed | eb73933f7ec390eaac4bb89ab94b5a8503cc0044 | submission/HUNT-004/messages.addresses-01 |
| [PERFORMANCE-0019](reports/PERFORMANCE-0019.md) | A relative path with a query is matched slowly before it is parsed | fixed | df329ebc149211705ee119aaf94920d88e435303 | submission/PERF-RUN-2026-12-26/addresses/draft1 |
| [RESOURCE-0001](reports/RESOURCE-0001.md) | A blocking client that refuses an awaited `refresh` or `before_send` leaves its HTTPX client open | fixed | dad3762bb560a629d6f7368a9f85ef9ec4ef6d2f | submission/refactor-review-01/B2 |
| SECURITY-0001 | Two users whose credentials are set on the HTTPX client can be given each other's cached pages | fixed | ae2f844e65733ee711e7645e3f06765384d8176a 0b56149377e5a171e126ce0f42c3d220ed1571c8 | HUNT-002/engine.exchange-01 |
| SECURITY-0002 | With an auth that picks between several keys, one user's page can be cached as another's | fixed | b9fc1f0c6182dc4631c052542d190e6f2eceec22 0b56149377e5a171e126ce0f42c3d220ed1571c8 | HUNT-002/engine.exchange-02 |
| SECURITY-0003 | A host whose password has an unencoded slash is accepted, and the password is printed | fixed | 6e587cfa17adb40ef2e4e3a72ebc31408863fa93 | HUNT-002/messages.origins-01 |
| SECURITY-0004 | A password with an unencoded `/`, in a complete address given to a call, is printed in errors and logs | fixed | 13a728721521924bffa54149693cce48d5b436d4 501f08d3248b42b5c21afb2d377462f997677857 | HUNT-002/messages.origins-02 |
| SECURITY-0005 | A path value that a server reads as `..` can reach another resource | fixed | f2ac8693f8c8b1caacf1fcf6f4047ac165e607ad | HUNT-002/messages.segments-01 |
| SECURITY-0006 | Credentials set on Endpoint's own HTTPX transport are sent to other hosts | fixed | 82a92c1af04fadecf6650eca81a9ebad80e13aeb | HUNT-002/transports.httpx-01 |
| SECURITY-0007 | A cookie or token in a malformed response is shown in the error | fixed | 7df74f0edb7dfd9aeeec6c3194d8bba91fac9a64 | HUNT-002/transports.httpx_messages-01 |
| SECURITY-0008 | HTTPX's request log shows a URL's fragment, and a token or password in it | fixed | 1598880b227665c04d48467755c0a3c2275145df | HUNT-002/transports.log_filter-01 |
| SECURITY-0009 | A long hostile link or redirect takes seconds to be refused | fixed | 329459bda586a817e1d51f3b0a85dd9025685eeb | HUNT-002/messages.origins-03 |
| SECURITY-0010 | A 230-byte answer from a server can freeze the whole program for seconds or hours | fixed | 5bcd2c7e1ec5528727eb84ec122faac9bfeb84bb 0cc86b1c6054f19ae0bf84d666f3ba10b424c848 | HUNT-002/messages.text-01 |
| SECURITY-0011 | A value filled into the port of an address can send the request to another host | fixed | 6dba355d3176a400f09a4bb43a6b208453c0a574 | HUNT-002/messages.addresses-01 |
| [SECURITY-0012](reports/SECURITY-0012.md) | A value filled into the end of a host name can send the request to another host | fixed | 34a7a19e9934851f68ad640c0746cb3cb3f40381 | submission/ep17-host-name-end |
| SIMPLICITY-0001 | The `Required` and `NotRequired` branch is never used | fixed | d18b7cb7cfbb59a39e96806f1e8dd1553c020065 | HUNT-001/adapters.structure-09 |
| SIMPLICITY-0002 | `status_error` has an `overrides` parameter that only tests use | fixed | 430aa2ea29d7e354023a17d1be24cd00173ef7bf | HUNT-001/errors.rules-02 |
| SIMPLICITY-0003 | The bytes check in `query_scalar` can never decide anything | rejected | Not worth changing: not worth fixing: the explicit bytes check states the documented refusal (`bytes, or iterable and not text`) instead of leaving it to the fact that bytes types define `__iter__`; `is_collection` names them the same way, and removing it changes nothing a caller sees | HUNT-001/messages.query-05 |
| TEST-0001 | Nothing checks that a second expiry renews again | fixed | f5229edb0bb2fe519b0fc5840f3d083a9e9a53b7 | HUNT-001/engine.hops-03 |
| TEST-0002 | No test shows that another origin gets no default query or client credential | fixed | d0bcaede826a962653cc076cb2062f173cf1296b | HUNT-001/engine.requests-04 |
| TEST-0003 | No test checks the bytes `DictAdapter.encode` writes | fixed | 3ddf3c6b301fcbde12d7c203cfe6535e6b8501d4 | HUNT-001/adapters.dictionary-03 |
| TEST-0004 | No test checks datetime, time or set output, or that a dataclass class is refused | fixed | 2bf84426b1bb4494cd9f28e437ef32f7ddc3f6e6 | HUNT-001/adapters.dumping-02 |
| TEST-0005 | Nothing checks that a dataclass can name a class declared in its own body | fixed | 0d21356c248b573ee657b70730b2478e046e7f7a | HUNT-001/adapters.fields-06 |
| TEST-0006 | No test that a written argument beats a default | fixed | bf2319ca38529fc1d9f6354e58a18b5e9905f82d | HUNT-001/adapters.generics-06 |
| TEST-0007 | No test that filling keeps Annotated metadata | fixed | b52594387fd16beda6d484208659f8bb185b68b1 | HUNT-001/adapters.generics-07 |
| TEST-0008 | No test of the UnionType rebuild on Python 3.12 | fixed | 96e74f55e7f29f8520f9dc89cdb2854b417499a8 | HUNT-001/adapters.generics-08 |
| TEST-0009 | No test that unchanged annotations are returned as they are | stale | Removing the early return now fails 15 tests, among them test_a_final_field_is_built_into_its_type (checked at 179ec98 on 3.12 and 3.14). | HUNT-001/adapters.generics-09 |
| TEST-0010 | No test of a class with a filled base and then a bare one | fixed | 0c3e50ecab8780e14f1bec64bbf5988651fd8499 | HUNT-001/adapters.generics-10 |
| TEST-0011 | No test sends a `type` alias of a model to the registry | fixed | add4c536f5cbde72e5186ad2148a6bcfced27ceb | HUNT-001/adapters.libraries-05 |
| TEST-0012 | Models in a dict, tuple, set, or after the first item are not tested with the registry | fixed | 51d2c2c4336d76771b73633d269112a58b47e0e5 | HUNT-001/adapters.libraries-06 |
| TEST-0013 | Nothing checks that JSON decoding is strict | fixed | 35c949476603dd5ebdde17a6aa78529d5bb3bc51 | HUNT-001/adapters.msgspec-06 |
| TEST-0014 | Nothing checks that `encode` maps a `ValueError` | stale | Dropping ValueError from encode now fails test_a_float_json_cannot_hold_is_not_sent_as_null (checked at 179ec98); a lone surrogate gives RequestEncodingError but no test sends one through MsgspecAdapter. | HUNT-001/adapters.msgspec-07 |
| TEST-0015 | No test checks which encodings are read, which are refused, or that numbers stay floats | fixed | 8adbaa3410fe0c0b4e8049f641e5498b6420c016 | HUNT-001/adapters.parsing-02 |
| TEST-0016 | No test checks coercion, the error cause, caching or non-model values | fixed | 8a955f10e5c38c35561672750d75e42781c064fa | HUNT-001/adapters.pydantic-07 |
| TEST-0017 | No test registers two rules | fixed | c154490dae1af1280aabc803c6ed3a0ca716ab3c | HUNT-001/adapters.registry-03 |
| TEST-0018 | No test checks that the registry keeps its adapters | fixed | 69ae6fb3042c49e4eed3a53880b1e03d1cfaa673 | HUNT-001/adapters.registry-04 |
| TEST-0019 | No test checks that a text body is quoted, or that a validation error keeps its cause | fixed | 4202b828d3279c2d2515a3db565646850406e19d | HUNT-001/adapters.stdlib-03 |
| TEST-0020 | Several promised behaviors have no test | fixed | 54e9def5c4eabf4dba60bdaf0d2a68bbbfa8cc95 | HUNT-001/adapters.structure-08 |
| TEST-0021 | Nothing tests which URL query names count | fixed | c44f2d6e6ebc4eae2db5ec74ee915f549d02ef90 | HUNT-001/auth.api_key-03 |
| TEST-0022 | Nothing tests a colon in the password or a non-ASCII one | fixed | aed28ba109a01fbde04420d430dbb0198b311d3c | HUNT-001/auth.basic-03 |
| TEST-0023 | Nothing tests a custom scheme | fixed | b6c25f86ac5ecd4951dc9a40fbdee7b0a5a6681e | HUNT-001/auth.bearer-01 |
| TEST-0024 | Nothing tests that a class with two type parameters is refused | fixed | 674ab2f688101d9adf01426afbb327ad448f7fec | HUNT-001/binding.generics-02 |
| TEST-0025 | Much of the fallback and the receiver check has no test | fixed | 463b87eb5d89ef18f41053dbb374b5e6dcab4911 | HUNT-001/binding.hints-05 |
| TEST-0026 | Nothing tests that only a path argument is left to a bound value | fixed | 73b73846976ca92f8868b1f78a0582fc359751f8 | HUNT-001/binding.plan-01 |
| TEST-0027 | Several refusals and marker forms have no test | fixed | f1dd0d11c5c9dae456dc5d35e8590e18bf26e43a | HUNT-001/binding.resolve-05 |
| TEST-0028 | Nothing checks that the methods of AsyncCache are awaited | fixed | 50b0c1496ef5a7cda8bef98dfc185173685444db | HUNT-001/cache.async_cache-01 |
| TEST-0029 | Nothing checks that `delete` and `clear` are saved | fixed | ad61ebdda23a605adda4caf05ec364f7ae64c7b8 | HUNT-001/cache.sqlite-03 |
| TEST-0030 | Nothing tests the client's error map on awaited `request` and `follow` | fixed | 3e3f380bffdbc6c601738d9cbef0c2d00d370a6d | HUNT-001/clients.async_client-01 |
| TEST-0031 | Nothing tests that a client's own settings win over the defaults | fixed | 25e1b4cff9c0053d403422764d57aab20500fe55 | HUNT-001/clients.base-06 |
| TEST-0032 | Nothing tests `bound=` on the client's own URLs | fixed | 6185480f9f462bb277bba28086db62a8669e28d4 | HUNT-001/clients.base-07 |
| TEST-0033 | Three promises of the checks are untested | fixed | d8dc6ab9b8aa052e6623d158194172b08d9ff48b | HUNT-001/clients.checks-04 |
| TEST-0034 | Tests miss a long row after the first, and a list row | fixed | ec875b4dc512b2353e597e314ef06ef392ace953 | HUNT-001/codecs.csv_codec-08 |
| TEST-0035 | No test in `tests` checks the order of the codec lookup | fixed | 9aef27699f93d3c7495f6deb950bba87288ded26 | HUNT-001/codecs.registry-01 |
| TEST-0036 | Nothing in `tests` checks that `application/csv` has a codec | fixed | 68b69fe4b61869ff7d143eff2316108c11f5dca3 | HUNT-001/codecs.registry-02 |
| TEST-0037 | No test refuses a DOCTYPE without an internal subset | fixed | 8856f966fbc0e2113be450157b3ddff5d508b487 | HUNT-001/codecs.xml_builder-02 |
| TEST-0038 | No test checks attribute namespaces, stripping, or the `ValueError` path | fixed | 761e54d98e46a34dd69508d31ca63f33186f184d | HUNT-001/codecs.xml_codec-05 |
| TEST-0039 | Nothing tests that `request` on a component with its own `HOST` sends credentials | fixed | 54745ff335908097df2dbd9d69103864f05375d8 | HUNT-001/components.base-04 |
| TEST-0040 | Nothing tests that the nearest `HOST`, `AUTH` and `ERRORS` win | fixed | 3b5edb1d8b42b04c2adca447405d345a8635c236 | HUNT-001/components.base-05 |
| TEST-0041 | Nothing tests that a component inherits its base class's `ERRORS` | fixed | a5a0fb6d47de9cae069acc61a6413ebf0b2a68b4 | HUNT-001/components.base-06 |
| TEST-0042 | A component's own `request` is barely tested | fixed | 5dc29a43a30269e027ab2d140227e6e2e395dc9e | HUNT-001/components.component-01 |
| TEST-0043 | No test covers a text body under JSON, a model sent through a codec, or another multipart type | fixed | 7affca4b2a1c9c875178168e7382a464d875c730 | HUNT-001/engine.bodies-03 |
| TEST-0044 | Nothing checks that a blocking client closes the engine when a step is interrupted | fixed | f2b945d660d12ae0579953dc5c6217e88c0033cd | HUNT-001/engine.drivers-01 |
| TEST-0045 | No test covers three rules of revalidation | fixed | 3c2b4b12112a69eb9b06f18765f4d1d61e934dfa | HUNT-001/engine.exchange-03 |
| TEST-0046 | Error bodies read by a codec are only half tested | fixed | 5bc2fe17dafba48efd00f402c0f08417781118f5 | HUNT-001/engine.failures-02 |
| TEST-0047 | Nothing checks that a 303 drops the query and the upload | fixed | c3b2c3e89accf6fadffbb232308c62ab659879ab | HUNT-001/engine.hops-04 |
| TEST-0048 | Nothing checks a redirected HEAD, or a 401 the call accepts | fixed | 7c9e06e4f918e97a9e1d7787b9a10d192f4da081 | HUNT-001/engine.hops-05 |
| TEST-0049 | No test covers text content or an over-long file tuple | fixed | 8c8dce163681dd1052281461149bd5dd599e0b96 | HUNT-001/engine.parts-02 |
| TEST-0050 | Nothing checks renewal nested through a second client | fixed | d97668f26df6bdaa2772a822aa81712e7ec54d3d | HUNT-001/engine.renewal-01 |
| TEST-0051 | No test follows a relative link under a host with a path, or a bad link with a password | fixed | c2979c94d666388fbbc5631ae9f04ef321739483 | HUNT-001/engine.requests-05 |
| TEST-0052 | No test covers an optional `type` alias, `Optional` on 3.12, or a `null` body for a model that allows it | fixed | d565c2507204f8c221f59c42c8128fcf1713d2f8 | HUNT-001/engine.responses-01 |
| TEST-0053 | The status table is tested against itself | fixed | b247bdf2e595fd827c0df80fbd6955f17b95c29c | HUNT-001/errors.rules-01 |
| TEST-0054 | No test checks two promises of `combine_errors` | fixed | 89a0d23e4ad21bcde22f41ea14ed9a9cfecff4a1 | HUNT-001/errors.status-01 |
| TEST-0055 | Bound values and the scheme check are not tested | fixed | 200a4603774a5501d0b06506d0e22a431caa77c4 | HUNT-001/messages.addresses-05 |
| TEST-0056 | Nothing checks that a failed or cancelled bare loop closes the stream | stale | Already caught by test_a_loop_that_fails_closes_the_stream[awaited-*] and test_an_awaited_read_that_failed_fails_again; both mutations confirmed on 3.12 and 3.14 by a second agent | HUNT-001/messages.async_stream-02 |
| TEST-0057 | Nothing checks that closing twice releases once | fixed | 2eafb7f4754fe1c7baa5e49db7ff28ce04ee70d4 | HUNT-001/messages.async_stream-03 |
| TEST-0058 | Nothing checks that leaving the with block closes an unread stream | stale | Already caught by test_a_break_leaves_an_awaited_stream_open_until_the_block_ends and test_an_awaited_stream_left_early_releases_its_connection; mutation confirmed on 3.12 and 3.14 by a second agent | HUNT-001/messages.async_stream-04 |
| TEST-0059 | No test drops the byte order mark when the header names UTF-8 | fixed | 8fa1382605b081e2f8f0b323d9b9cdc06e8accc4 | HUNT-001/messages.lines-03 |
| TEST-0060 | Space before `;` in a media type is not tested | fixed | 31cf574a0112b7e8e51c6ac7e5470ec09c5db5ec | HUNT-001/messages.media-01 |
| TEST-0061 | Nothing checks that the key, headers and params stay out of `repr` | fixed | 33b780cc63fc173e43bf8468cbf0fc25db87ed15 | HUNT-001/messages.options-03 |
| TEST-0062 | No test fails if same_origin ignores the scheme | fixed | 1f682a1eb5063fb783e2a9d6935383c1b31a1147 | HUNT-001/messages.origins-02 |
| TEST-0063 | Encoders in mappings, other mapping types and several refusals are not tested | fixed | 37a98160e99f895eec7f8d2e10863435a459595f | HUNT-001/messages.query-03 |
| TEST-0064 | Tests miss who wins in `with_headers`, and which uploads may be repeated | fixed | 96d796aef0c892490ee59dbe1f83fb9fbfd99995 | HUNT-001/messages.request-06 |
| TEST-0065 | No test covers a date without a time zone | fixed | 90aa18049bb1a0a1357fbf1321951b373d35938c | HUNT-001/messages.response-05 |
| TEST-0066 | Only `:` of the literal path characters is tested | fixed | f8e44544d7532c21aa8dc822ce12ca5004149da4 | HUNT-001/messages.segments-03 |
| TEST-0067 | Nothing tests what `same_segment` treats as alike | fixed | 02d3901af5d483aeb7ae623742a15994665d3ac2 | HUNT-001/messages.segments-04 |
| TEST-0068 | Nothing checks that a failed loop closes the stream | fixed | 9a0836aa022d280dc12d2469274e0cda43f82d9a | HUNT-001/messages.stream-03 |
| TEST-0069 | Nothing checks that lines which cannot be read close the stream | fixed | c7a0b139e87220894dd2235fb2a4101f51cf7948 | HUNT-001/messages.stream-04 |
| TEST-0070 | Nothing checks that read() keeps the status and headers | fixed | f2885b0e2dbb306cb6172507b9cf14c7a4556ebb | HUNT-001/messages.stream-05 |
| TEST-0071 | Nothing checks that closing twice releases once | fixed | 3f3d3213a555624c5b5f46df5d69b78a23a396d0 | HUNT-001/messages.stream-06 |
| TEST-0072 | Nothing checks what leaving the with block does | stale | Mutations 19 and 20 are caught in both modes at d34503d by test_leaving_a_stream_early_closes_it, test_a_break_leaves_a_stream_open_until_the_block_ends and its awaited twin (checked by a second agent). | HUNT-001/messages.stream-07 |
| TEST-0073 | Name characters, extra slashes and render messages are not tested | fixed | fc022b8a12edc5482a2c3a4e190e0db965496dd9 | HUNT-001/messages.template-06 |
| TEST-0074 | No test checks that a charset is matched by codec, not by spelling | fixed | 135bfcdbf5b0ef022d3e29c58109d6d1d4924317 | HUNT-001/messages.text-02 |
| TEST-0075 | A positional `resource` path is not really tested | fixed | 2f025b6635aad78624b70c0c8d16a59526355f64 | HUNT-001/mounts.decorators-02 |
| TEST-0076 | No test checks what a child mount inherits from a fixed parent | fixed | 5b0af4011f5f70ee4fac34517e6d0b73e7fd76c1 | HUNT-001/mounts.mount-03 |
| TEST-0077 | Nothing tests `send_none`, `None` spread fields or a spread `encoder=` | fixed | f7ded6d23101975270a999afd0fd94762e64abd0 | HUNT-001/operations.arguments-03 |
| TEST-0078 | Nothing in `tests` checks `auth=` on an operation | fixed | 0f3d4f35ba68b87f051fab89b56dfb8d793f0110 | HUNT-001/operations.base-04 |
| TEST-0079 | Nothing tests that two components at one path keep their own plan | fixed | 65984c397b5bff2df56b81b7d714aea1a5938f14 | HUNT-001/operations.base-05 |
| TEST-0080 | Nothing checks the type of an `async def` declaration | fixed | cb7e80d3db5e5808c23720dd7d248e8e05efb0d7 | HUNT-001/operations.declarator-01 |
| TEST-0081 | Nothing type-checks a page whose items may be `None` | fixed | 82c8efce1cec9d37ae1fedf81de1aece420912ac | HUNT-001/operations.item_page-01 |
| TEST-0082 | The `.items()` overload for a plain list is not checked | fixed | 9988d7f03dcefeea5a5c63a203abea6a532306c3 | HUNT-001/operations.paged_call-04 |
| TEST-0083 | Most rules for telling pages apart, and for what a link GET carries, are untested | fixed | 24f0261fd7e1514fdc85733cb58fe3bb347844ac | HUNT-001/operations.pages-03 |
| TEST-0084 | Nothing tests that an empty body needs no media type | fixed | 6a0073bd7182759b939a381647f367201190f784 | HUNT-001/operations.results-01 |
| TEST-0085 | No test checks that an awaited page is fetched only when the loop reaches it | fixed | 60debc7f95808180f6a0a8da3f90ea37ad57b29d | HUNT-001/pagination.async_walk-01 |
| TEST-0086 | No test follows a token of `0` | fixed | aae1d2760648ff8f5232ce1802bf168f82e2a830 | HUNT-001/pagination.walk-02 |
| TEST-0087 | No test checks that a refused page is never requested | fixed | 541d70734b882175708ac439da7f53c95a63c813 | HUNT-001/pagination.walk-03 |
| TEST-0088 | No test checks every underscore is replaced, or that an alias is kept as written | fixed | 111dc3345200a953d3ee9750acdbb7091069e7e6 | HUNT-001/params.header-01 |
| TEST-0089 | No test checks the values of `Location` | fixed | aed0c1adc0e60769ac4d8e27e31c358f71c9af00 | HUNT-001/params.location-01 |
| TEST-0090 | Nothing tests what `send_none` does, or that `spread` drops `None` | stale | Already caught: send_none by test_an_empty_parameter_with_an_enum_name_is_named_by_its_value (added with engine.requests-02, ad5e428), spread by test_a_spread_argument_omits_none_fields_and_encodes_the_rest; all three mutations confirmed by a second agent | HUNT-001/params.query-01 |
| TEST-0091 | No test pins when it waits, or that the wait is never negative | fixed | 4dcf8417d465a3e045c6be3f477dc3ac74aeea87 | HUNT-001/ratelimit.reset-02 |
| TEST-0092 | No test checks that a newer reading replaces the old one | fixed | b0642abac3625be99c7623241748e2a98c25b57f | HUNT-001/ratelimit.tracker-01 |
| TEST-0093 | Nothing checks that a capacity or refill of zero is accepted | fixed | 9fe0ae15d1af3ef9b7ab4d05a53613c3012186b7 | HUNT-001/retry.budget-02 |
| TEST-0094 | Nothing checks that threads sharing a budget cannot overspend it | fixed | bb2d402a641610990ae79eef558c32695a9e046d | HUNT-001/retry.budget-03 |
| TEST-0095 | Nothing checks that the wait is random below the bound | fixed | 66199962023155a5e6fb5f58a05e5a6f9fb86157 | HUNT-001/retry.policy-03 |
| TEST-0096 | Nothing checks the listed method, or that an OperationInfo goes in a set | fixed | 14ba85d1061e198425ea4ebed931e4c47b830221 | HUNT-001/testing.inventory-01 |
| TEST-0097 | Nothing checks that a route's own content type wins | fixed | acda11b071e15403ca2805a4afe8bc098177b77c | HUNT-001/testing.route-01 |
| TEST-0098 | Nothing checks blank query values, query order, host case, method case or the hidden password | fixed | 2837d3c719df16fb3ff4998c9f0a8c91fab2c4c9 | HUNT-001/testing.router-05 |
| TEST-0099 | Nothing checks that a mock stream's head has no body | fixed | ba0e44ee77817bae7735b0da100b7f0758d7ac84 | HUNT-001/testing.transport-02 |
| TEST-0100 | No test shows that the async transport installs the log filter | fixed | 9a25919946a72e3aea63b4ee69d1cd1f302b3773 | HUNT-001/transports.async_httpx-01 |
| TEST-0101 | No test checks that a streamed call's query stays out of the log | stale | Already caught by examples/httpbin test_no_logger_shows_a_query_or_a_password[sync-stream] and [async-stream]; mutation confirmed by a second agent | HUNT-001/transports.httpx-01 |
| TEST-0102 | No test covers a response header that arrives twice | fixed | d3586d4f45d5addfd3627602aa6c64be05e3b237 | HUNT-001/transports.httpx_messages-05 |
| TEST-0103 | No test reads the headers of a stream | fixed | 901de327d09e8e0d048619f92c68d7b38cf8b217 | HUNT-001/transports.httpx_messages-06 |
| TEST-0104 | No test checks that the filter is added once | fixed | b12cd25327790ce928457d24293031fc5b9af798 | HUNT-001/transports.log_filter-01 |
| TEST-0105 | Several rewrite and file guarantees have no test | fixed | 7aeda45318f807776d7d368656b363c198b6d80b | HUNT-001/twin-06 |
| TEST-0106 | No test guards reading a name from the function a resource is declared in | fixed | 03f18a384a337fa1591fe95fbc3f45ef3452e458 | HUNT-002/binding.hints-04 |
| TEST-0107 | If the protection against a hostile `Link` header is lost, the tests still pass, only a minute slower | fixed | 56c777805343d89775558230c13e0b13cc7a28e4 | HUNT-002/messages.response-01 |
| TEST-0108 | Nothing tests that a later page's own header wins over the first page's | fixed | 17eb2a0ef5c9888c5ea8e59d55108b39c6a71b43 | HUNT-002/operations.pages-03 |
| TEST-0109 | No test checks `send_none` on an ordinary parameter name | fixed | 10c0594577314eae8b69bc1ec87856be0d329bd1 | HUNT-002/params.query-01 |
| TEST-0110 | The timeout test can fail on a busy machine with nothing wrong | fixed | 20cd7d3fac3019d79174ff3378cfcfe0ed37c43c | HUNT-002/transports.httpx-04 |
| TEST-0111 | No test guards the message for a line break in a header that mentions `Content-Length` | fixed | 81b4bf8df868d589ab519f15b60795d2f1d31a76 | HUNT-002/transports.httpx_messages-05 |
| TEST-0112 | Registry fallback guard lacks a regression test | fixed | 9049f171aced20550912eaca2c3385ba67dbe348 | HUNT-001/U-64/residual |
| TEST-0113 | The slow-answer timeout was too short | fixed | 9e46a383fb8af34b3c823d49fd37965820a1adc1 | HUNT-001/U-41 |
| TEST-0114 | A second Aliased definition hid the first | fixed | 9e46a383fb8af34b3c823d49fd37965820a1adc1 | HUNT-001/U-88 |
| [TEST-0115](reports/TEST-0115.md) | Three adapter tests fail on Pydantic 2.7 to 2.13, which the compatibility page supports | fixed | ee40a4d25bcb831ddcf9ec7d86e5a71d41213bb1 | submission/ep17/adapters/pydantic-missing-hook-tests |
| [TEST-0116](reports/TEST-0116.md) | Endpoint's tests cannot start where `pytest-asyncio` is installed | fixed | 207b2898bc996c18bc610d948c9f8857e52380ed | submission/refactor-review-01/PYTEST |
| [TEST-0117](reports/TEST-0117.md) | A test of spread bytes fails at random on Python 3.14 under coverage | fixed | 951d2dc7d5d424f81ace1c3737fb2887c4a8885b | submission/refactor-review-02/N2 |
| [TEST-0118](reports/TEST-0118.md) | The Pydantic alias key test fails on the oldest supported Pydantic | fixed | 7b4885f33897b10475676901210bd02613673bea | submission/PERF-RUN-2026-12-26/type-parts/draft1 |
| TYPING-0001 | Asking Python for the parameters of `.pages` or `.items` shows only `*args, **kwargs` | fixed | c1eb44fcf3a58dc0596e538c0f9129f4e5c05d8f 32be95a148e78320a089a2274f412b72bb2d1b3e | HUNT-002/operations.blocking-01 |
| [TYPING-0002](reports/TYPING-0002.md) | Type checkers reject `ERRORS = {404: None}`, which components and operations accept | fixed | 40b79a86c2d2fb6057889dcd1749724d9cc6c2e8 | submission/refactor-review-01/B3 |
| [TYPING-0003](reports/TYPING-0003.md) | Type checkers reject `None` in `CODECS`, which switches a built-in codec off | fixed | 0015f16fb655f8ffda6baaf504b9db856e310e61 | submission/refactor-review-01/B5 |
| [TYPING-0004](reports/TYPING-0004.md) | Type checkers reject `HTTPXTransport(timeout=httpx2.Timeout(...))`, which works | fixed | 20a25ef5376c4643a50cab72a62a7aa1ad7b4f9e | submission/refactor-review-01/B9 |
| [TYPING-0005](reports/TYPING-0005.md) | `Request.params` is typed as text alone, though a value may be `bytes` | fixed | dad3762bb560a629d6f7368a9f85ef9ec4ef6d2f | submission/refactor-review-01/PARAMS |
| [TYPING-0006](reports/TYPING-0006.md) | `from_manifest` is typed as a base class that a client's `transport=` refuses | fixed | dad3762bb560a629d6f7368a9f85ef9ec4ef6d2f | submission/refactor-review-01/MANIFEST |
