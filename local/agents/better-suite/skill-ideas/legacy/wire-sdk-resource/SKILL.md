---
name: wire-sdk-resource
description: Add a resource family or expose an existing endpoint through a typed Python SDK with multiple domain namespaces and optional capabilities.
---

# Wire an SDK resource

Start with one supported namespace and one that lacks the capability. Trace a sibling operation from its public import through the client and namespace to the resource, repository and response model. Record which layers already provide the behavior.

1. Choose the smallest extension point. If the generic resource already handles the route, bind the concrete model and repository in the namespace. Keep a unique route or payload in the domain that owns it. Shared resource and query modules should accept types or callbacks without importing concrete clients.
2. Follow how an absent model disables a resource. Preserve the capability check before plan lookup or HTTP. An unsupported collection and a supported empty collection need different outcomes.
3. Check path construction for version, language and parent scope. Reuse the request boundary for replay and persistence. Preserve the sibling return convention for a single awaited record, an async iterator or a lazy search result.
4. Follow existing exports and client accessors. Where runtime search is inherited, narrow the keyword schema with the domain's typed parameter dictionary and type-checking-only signature. Keep defaults and result types aligned with the runtime method.

## Acceptance example

For a collection available in only one catalog, exercise the public client with a fake response. Assert the path and concrete item type. Use a second catalog to prove the unsupported call makes zero requests. Check a local read from seeded storage where supported. Run surface tests and the configured type checker, since runtime tests cannot exercise annotation-only overrides.
