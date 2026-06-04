---
layout: Conceptual
title: Microsoft OpenTelemetry Distro | Microsoft Learn
canonicalUrl: https://learn.microsoft.com/en-us/microsoft-agent-365/developer/microsoft-opentelemetry
breadcrumb_path: ../breadcrumb/agent365/toc.json
uhfHeaderId: MSDocsHeader-Agent365
feedback_system: Standard
permissioned-type: public
ms.service: agent-365
ms.custom: test
ms.subservice: developer
description: Learn how to use the Microsoft OpenTelemetry Distro to enable observability across Microsoft services, including Agent 365, Microsoft Foundry, and Azure Monitor.
author: nikhilNava
ms.topic: concept-article
ms.reviewer: jdaly
ms.date: 2026-05-29T00:00:00.0000000Z
ms.author: nikhilc
contributors:
- mmcc
- ajmfehr
locale: en-us
document_id: a56ebe04-915d-d104-384c-dc59e6ff565c
document_version_independent_id: a56ebe04-915d-d104-384c-dc59e6ff565c
updated_at: 2026-05-29T20:45:00.0000000Z
original_content_git_url: https://github.com/MicrosoftDocs/agent365-docs-pr/blob/main/agent365-docs/developer/microsoft-opentelemetry.md
gitcommit: https://github.com/MicrosoftDocs/agent365-docs-pr/blob/bc1f5db9877136f8188eca1599b915069d8a9605/agent365-docs/developer/microsoft-opentelemetry.md
git_commit_id: bc1f5db9877136f8188eca1599b915069d8a9605
site_name: Docs
depot_name: Learn.agent365
page_type: conceptual
toc_rel: ../toc.json
feedback_product_url: ''
feedback_help_link_type: ''
feedback_help_link_url: ''
word_count: 5379
asset_id: developer/microsoft-opentelemetry
moniker_range_name: 
monikers: []
item_type: Content
source_path: agent365-docs/developer/microsoft-opentelemetry.md
platformId: 09e0b85c-ad86-a961-1e68-238d6162d214
---

# Microsoft OpenTelemetry Distro | Microsoft Learn

Microsoft OpenTelemetry Distro is a unified observability distribution that provides a single onboarding experience for collecting traces, metrics, and logs from agentic and nonagentic applications. It supports observability for Microsoft Agent 365, Microsoft Foundry, Azure Monitor, and any OpenTelemetry Protocol (OTLP)-compatible backend. The distro supports .NET, Node.js, and Python, and replaces fragmented setup across multiple observability stacks with one import and one configuration call.

## Key benefits

The Microsoft OpenTelemetry Distro provides these benefits:

- **One package, one API**: Replace multiple exporter and instrumentation packages with a single dependency.
- **Multi-backend support**: Send telemetry to Azure Monitor, any OpenTelemetry Protocol (OTLP)-compatible endpoint such as Datadog, Grafana, or New Relic, and Microsoft Agent 365 at the same time.
- **Built-in instrumentations**: Use automatic instrumentation for HTTP, databases, Azure SDK, Azure Functions, and more with no extra configuration.
- **Standards-based**: Build on [OpenTelemetry](https://opentelemetry.io/), the industry-standard observability framework.
- **Minimal boilerplate**: Add one import and one function call to your application entry point.

## Installation and configuration

This guidance shows you how to add observability to your application with Microsoft OpenTelemetry Distro. The Distro automatically collects traces, metrics, and logs with built-in instrumentations, and exports the telemetry to Azure Monitor, any OpenTelemetry Protocol (OTLP) endpoint, or Microsoft Agent 365.

### Install library

To get started with the Microsoft OpenTelemetry Distro, install the appropriate library for your development platform by using your language's package manager.

# [Python](#tab/python)
**Prerequisites:** Python 3.10 or later.

```bash
pip install microsoft-opentelemetry
```

# [Node.js](#tab/nodejs)
**Prerequisites:** Node.js 18 or later. ESM apps require Node.js 20.6.0 or later.

```bash
npm install @microsoft/opentelemetry
```

Important

Call `useMicrosoftOpenTelemetry()` as early as possible in your application entry point so instrumentations can patch libraries before they're loaded.

For ESM apps, register instrumentation hooks before importing any instrumented modules. Use the `--import` flag at startup:

```bash
node --import @microsoft/opentelemetry/loader ./dist/index.js
```

# [.NET](#tab/dotnet)
Install the `Microsoft.OpenTelemetry` NuGet package. This single package includes the Agent 365 observability runtime, hosting integration, auto-instrumentation for supported AI frameworks, and standard OpenTelemetry libraries.

```xml
<PackageReference Include="Microsoft.OpenTelemetry" />
```

Or use the .NET CLI:

```bash
dotnet add package Microsoft.OpenTelemetry
```

Note

If the package isn't available on the public NuGet feed, add a `nuget.config` file in your project root. See the [.NET repository README](https://github.com/microsoft/opentelemetry-distro-dotnet/blob/main/README.md) for feed configuration.

---

### Configuration

The Agent 365 exporter doesn't use a connection string. It discovers its endpoint automatically based on tenant. To enable export to Agent 365, set the exporter target and provide a token resolver that returns an access token for a given agent ID and tenant ID.

# [Python](#tab/python)
Call `use_microsoft_opentelemetry()` to enable observability.

```python
from microsoft.opentelemetry import use_microsoft_opentelemetry
from microsoft.opentelemetry.a365.hosting.token_cache_helpers import AgenticTokenCache

token_cache = AgenticTokenCache()

use_microsoft_opentelemetry(
    enable_a365=True,
    a365_token_resolver=lambda agent_id, tenant_id: (
        (t := asyncio.run(token_cache.get_observability_token(agent_id, tenant_id)))
        and t.token or None
    ),
)
```

For custom token resolution (instead of the default token resolver), see Manual token resolver.

You can customize the exporter behavior by passing optional `a365_*` kwargs to `use_microsoft_opentelemetry()`.

| Parameter | Description | Default |
| --- | --- | --- |
| `a365_use_s2s_endpoint` | When `True`, uses the service-to-service endpoint path. | `False` |
| `a365_max_queue_size` | Maximum queue size for the batch processor. | `2048` |
| `a365_scheduled_delay_ms` | Delay in milliseconds between export batches. | `5000` |
| `a365_exporter_timeout_ms` | Timeout in milliseconds for the export operation. | `30000` |
| `a365_max_export_batch_size` | Maximum batch size for export operations. | `512` |

# [Node.js](#tab/nodejs)
Use `ObservabilityManager` with `AgenticTokenCacheInstance` to handle token caching automatically:

```typescript
import { useMicrosoftOpenTelemetry, AgenticTokenCacheInstance } from '@microsoft/opentelemetry';
import { resourceFromAttributes } from '@opentelemetry/resources';

useMicrosoftOpenTelemetry({
  resource: resourceFromAttributes({
    'service.name': 'Default Token Cache Sample',
    'service.version': '1.0.0',
  }),
  azureMonitor: {
    enabled: Boolean(process.env.APPLICATIONINSIGHTS_CONNECTION_STRING),
  },
  instrumentationOptions: {
    http: { enabled: false },
  },
  a365: {
    enabled: process.env.ENABLE_A365_OBSERVABILITY_EXPORTER !== 'false',
    tokenResolver: (agentId, tenantId) =>
      AgenticTokenCacheInstance.getObservabilityToken(agentId, tenantId) ?? '',
  },
});
```

For custom token resolution (instead of the default token resolver), see Manual token resolver.

You can customize the exporter behavior by setting optional properties on the `a365` object.

| Property | Description | Default |
| --- | --- | --- |
| `useS2SEndpoint` | When `true`, uses the service-to-service endpoint path. | `false` |
| `maxQueueSize` | Maximum queue size for the batch processor. | `2048` |
| `scheduledDelayMilliseconds` | Delay in milliseconds between export batches. | `5000` |
| `exporterTimeoutMilliseconds` | Timeout in milliseconds for the entire export operation. | `90000` |
| `httpRequestTimeoutMilliseconds` | Timeout in milliseconds for each individual HTTP request to the backend. | `30000` |
| `maxExportBatchSize` | Maximum batch size for export operations. | `512` |

For full configuration options and environment variables, see the [JavaScript repository README](https://github.com/microsoft/opentelemetry-distro-javascript/blob/main/README.md).

# [.NET](#tab/dotnet)
In `Program.cs`, call `UseMicrosoftOpenTelemetry()` to enable observability. The `ExportTarget` flags enum controls where telemetry is sent - combine targets with `|` (for example, `ExportTarget.Console | ExportTarget.Agent365`).

**Auto (DI) token cache** (recommended for Agent Framework apps):

When you don't set `TokenResolver`, the distro automatically registers `IExporterTokenCache<AgenticTokenStruct>` via DI. Your agent calls `RegisterObservability()` at runtime to supply credentials, and the cache handles token acquisition and refresh.

```csharp
// Program.cs — no TokenResolver needed
builder.UseMicrosoftOpenTelemetry(o =>
{
    o.Exporters = ExportTarget.Agent365;
    // TokenResolver is auto-registered via the agentic token cache in DI, with required imports in the next code snippet.
});
```

```csharp
using Microsoft.Agents.A365.Observability.Hosting.Caching;
using Microsoft.Agents.A365.Observability.Runtime.Common;

// In your agent class
public class MyAgent : AgentApplication
{
    private readonly IExporterTokenCache<AgenticTokenStruct> _agentTokenCache;

    public MyAgent(AgentApplicationOptions options,
        IExporterTokenCache<AgenticTokenStruct> agentTokenCache) : base(options)
    {
        _agentTokenCache = agentTokenCache;
    }

    protected async Task MessageActivityAsync(
        ITurnContext turnContext, ITurnState turnState, CancellationToken cancellationToken)
    {
        _agentTokenCache.RegisterObservability(
            turnContext.Activity.Recipient.AgenticAppId,
            turnContext.Activity.Recipient.TenantId,
            new AgenticTokenStruct(
                userAuthorization: UserAuthorization,
                turnContext: turnContext,
                authHandlerName: "AGENTIC"),
            EnvironmentUtils.GetObservabilityAuthenticationScope());
    }
}
```

For custom token resolution (instead of the default token resolver), see Manual token resolver.

You can customize the exporter behavior by setting optional properties on `o.Agent365.Exporter`.

| Property | Description | Default |
| --- | --- | --- |
| `UseS2SEndpoint` | When `true`, uses the service-to-service endpoint path. | `false` |
| `MaxQueueSize` | Maximum queue size for the batch processor. | `2048` |
| `ScheduledDelayMilliseconds` | Delay in milliseconds between export batches. | `5000` |
| `ExporterTimeoutMilliseconds` | Timeout in milliseconds for the export operation. | `30000` |
| `MaxExportBatchSize` | Maximum batch size for export operations. | `512` |

Note

`ENABLE_A365_OBSERVABILITY_EXPORTER` is a Python and JavaScript concept. In .NET, the Agent 365 exporter is controlled entirely in code via `ExportTarget.Agent365`.

---

## Propagate context

To maintain observability across distributed Agent 365 operations, you need to propagate context. When you propagate context through your agents and services, you ensure that traces, logs, and metrics are properly correlated across the entire request lifecycle. This correlation is required for a complete and effective Microsoft Agent 365 monitoring experience.

### Baggage attributes

Use `BaggageBuilder` to set contextual information that flows through all spans in a request. The SDK implements a `SpanProcessor` that copies all nonempty baggage entries to newly started spans without overwriting existing attributes.

# [Python](#tab/python)
```python
from microsoft.opentelemetry.a365.core import BaggageBuilder

with (
    BaggageBuilder()
    .tenant_id("tenant-123")
    .agent_id("agent-456")
    .conversation_id("conv-789")
    .build()
):
    # Any spans started in this context will receive these as attributes
    pass
```

To auto-populate the `BaggageBuilder` from the `TurnContext`, use the `populate` helper in the `microsoft-opentelemetry` package. This helper automatically extracts caller, agent, tenant, channel, and conversation details from the activity.

```python
from microsoft.opentelemetry.a365.core import BaggageBuilder
from microsoft.opentelemetry.a365.hosting.scope_helpers.populate_baggage import populate

builder = BaggageBuilder()
populate(builder, turn_context)

with builder.build():
    # Baggage is auto-populated from the TurnContext activity
    pass
```

# [Node.js](#tab/nodejs)
```javascript
import { BaggageBuilder, InvokeAgentScope, ExecuteToolScope } from '@microsoft/opentelemetry';

// Create and apply baggage context
const baggageScope = new BaggageBuilder()
  // Core identifiers
  .tenantId('tenant-123')
  .agentId('agent-456')
  .conversationId('conv-789')
  .build();

// Execute operations within the baggage context
baggageScope.run(() => {
  // All spans created within this context will inherit the baggage values

  // Invoke another agent
  const agentScope = InvokeAgentScope.start(request, scopeDetails, agentDetails);
  // ... agent logic

  // Execute tools
  const toolScope = ExecuteToolScope.start(request, toolDetails, agentDetails);
  // ... tool logic
});
```

To auto-populate the `BaggageBuilder` from the `TurnContext`, use the `fromTurnContext` helper in the `@microsoft/opentelemetry` package. This helper automatically extracts caller, agent, tenant, channel, and conversation details from the activity.

```javascript
import { BaggageBuilder, BaggageBuilderUtils } from '@microsoft/opentelemetry';

const baggageScope = BaggageBuilderUtils.fromTurnContext(new BaggageBuilder(), context)
  .invokeAgentServer(context.activity.serviceUrl, 3978)
  .build();

baggageScope.run(() => {
  // Baggage is auto-populated from the TurnContext activity
});
```

# [.NET](#tab/dotnet)
```csharp
using Microsoft.Agents.A365.Observability.Runtime.Common;

using var baggageScope = new BaggageBuilder()
    .TenantId("tenant-123")
    .AgentId("agent-456")
    .ConversationId("conv-789")
    .Build();
// Any spans started in this context will receive them as attributes.
```

To auto-populate the `BaggageBuilder` from the `ITurnContext`, use the `FromTurnContext` extension method in the `Microsoft.Agents.A365.Observability.Hosting` package. This method automatically extracts caller, agent, tenant, channel, and conversation details from the activity.

```csharp
using Microsoft.Agents.A365.Observability.Runtime.Common;
using Microsoft.Agents.A365.Observability.Hosting.Extensions;

using var baggageScope = new BaggageBuilder()
    .FromTurnContext(turnContext)
    .Build();
```

---

### Baggage middleware

If your agent uses the hosting integration package, register baggage middleware to automatically populate baggage for every incoming request. This step removes the need to call `BaggageBuilder` manually in each activity handler.

# [Python](#tab/python)
In Python, register baggage middleware through `ObservabilityHostingManager.configure()` rather than directly on the adapter.

```python
from microsoft.opentelemetry.a365.hosting import ObservabilityHostingManager, ObservabilityHostingOptions

options = ObservabilityHostingOptions(enable_baggage=True)
ObservabilityHostingManager.configure(adapter.middleware_set, options)
```

The middleware skips baggage setup for async replies (`ContinueConversation` events) to avoid overwriting baggage that the originating request already set.

# [Node.js](#tab/nodejs)
Register `BaggageMiddleware` on the adapter. It automatically extracts caller, agent, tenant, channel, and conversation details from every incoming `TurnContext` and wraps the request in a baggage scope.

```javascript
import { BaggageMiddleware } from '@microsoft/opentelemetry';

// Option 1: Register middleware directly on the adapter
adapter.use(new BaggageMiddleware());
```

Alternatively, use `ObservabilityHostingManager` to configure baggage middleware along with other hosting features.

```javascript
import { ObservabilityHostingManager } from '@microsoft/opentelemetry';

const manager = new ObservabilityHostingManager();
manager.configure(adapter, { enableBaggage: true });
```

The middleware skips baggage setup for async replies (`ContinueConversation` events) to avoid overwriting baggage that the originating request already set.

# [.NET](#tab/dotnet)
Register `BaggageTurnMiddleware` on the adapter. It automatically extracts caller, agent, tenant, channel, and conversation details from every incoming `ITurnContext` and wraps the request in a baggage scope.

```csharp
using Microsoft.Agents.A365.Observability.Hosting.Middleware;

adapter.Use(new BaggageTurnMiddleware());
```

The middleware skips baggage setup for async replies (`ContinueConversation` events) to avoid overwriting baggage that the originating request already set.

If you need HTTP-level baggage (for example, to set tenant and agent IDs before the Bot Framework pipeline runs), register `ObservabilityBaggageMiddleware` in the ASP.NET Core pipeline by using the `UseObservabilityRequestContext` extension method. You must provide a resolver function that extracts the tenant ID and agent ID from the HTTP context.

```csharp
using Microsoft.Agents.A365.Observability.Hosting.Middleware;

app.UseObservabilityRequestContext((httpContext) =>
{
    // Extract tenant and agent IDs from your request context
    var tenantId = GetTenantIdFromContext(httpContext);
    var agentId = GetAgentIdFromContext(httpContext);
    return (tenantId, agentId);
});
```

---

## Validate data is flowing in product

To view agent telemetry in Microsoft Purview or Microsoft Defender, make sure the following requirements are met:

- **Microsoft Purview**: Auditing must be turned on for your organization. For instructions, see [Turn auditing on or off](/en-us/purview/audit-log-enable-disable#turn-on-auditing).
- **Microsoft Defender**: Advanced hunting must be configured to access the `CloudAppEvents` table. For details, see [CloudAppEvents table in the advanced hunting schema](/en-us/defender-xdr/advanced-hunting-cloudappevents-table).

## Automatic instrumentation

The Microsoft OpenTelemetry Distro combines standard OpenTelemetry pipelines with Microsoft-curated instrumentation. The Distro can collect application telemetry, infrastructure telemetry, and agent or generative AI telemetry depending on language and configuration.

| Category | What it covers |
| --- | --- |
| Signal pipelines | Traces, metrics, and logs. |
| Resource detection | Service, host, cloud, and Azure runtime context where supported. |
| Infrastructure instrumentation | HTTP, ASP.NET Core, Azure SDK, database clients, and logging frameworks where supported. |
| Generative AI instrumentation | OpenAI, Azure OpenAI, Semantic Kernel, LangChain, OpenAI Agents SDK, and Agent Framework where supported. |
| Manual agent scopes | Agent invocation, tool execution, inference, and output telemetry where supported. |
| Exporters and processors | Azure Monitor, Microsoft Agent 365, OTLP, console output, span processors, log processors, and metric readers. |

### Instrumentation coverage

| Language | Common application instrumentation | Common agent and generative AI instrumentation |
| --- | --- | --- |
| Python | OpenTelemetry resources, processors, readers, logging, metrics, and traces. | Semantic Kernel, OpenAI Agents SDK, Agent Framework, LangChain, Microsoft Agent 365 baggage, and Microsoft Agent 365 scopes. |
| Node.js | HTTP, Azure SDK, Azure Functions, MongoDB, MySQL, PostgreSQL, Redis, Bunyan, and Winston. | OpenAI Agents SDK, LangChain, Microsoft Agent 365 baggage, and Microsoft Agent 365 scopes. |
| .NET | ASP.NET Core, HttpClient, SQL Client, Azure SDK, resource detection, metrics, and logs. | Semantic Kernel, OpenAI and Azure OpenAI, Agent Framework, Microsoft Agent 365 baggage, and Microsoft Agent 365 scopes. |

Automatic instrumentation listens to telemetry signals emitted by supported libraries and frameworks. Manual instrumentation is used when an application needs to describe agent-specific operations, such as invocation, tool execution, inference, or asynchronous output.

Add custom OpenTelemetry sources, meters, processors, or readers when your application emits telemetry that isn't covered by the built-in instrumentations.

### Built-in instrumentation libraries

Auto-instrumentation listens to telemetry emitted by supported frameworks and forwards it through the Distro's OpenTelemetry pipeline. For agent scenarios, set baggage such as tenant ID and agent ID before the instrumented framework creates spans.

| Framework | Python | Node.js | .NET |
| --- | --- | --- | --- |
| Semantic Kernel | Supported | Not supported | Supported |
| OpenAI and OpenAI Agents SDK | Supported | Supported | Supported |
| Agent Framework | Supported | Not supported | Supported |
| LangChain | Supported | Supported | Not listed |

### Semantic Kernel

# [Python](#tab/python)
```python
from microsoft.opentelemetry import use_microsoft_opentelemetry

def token_resolver(agent_id, tenant_id):
    return "your-token"

use_microsoft_opentelemetry(
    enable_a365=True,
    a365_token_resolver=token_resolver,
    instrumentation_options={
        "semantic_kernel": {"enabled": True},
    },
)
```

# [Node.js](#tab/nodejs)
Semantic Kernel auto-instrumentation isn't supported for Node.js.

# [.NET](#tab/dotnet)
Semantic Kernel instrumentation is enabled by default. To disable it, set the instrumentation option explicitly.

```csharp
builder.UseMicrosoftOpenTelemetry(o =>
{
    o.Instrumentation.EnableSemanticKernelInstrumentation = false;
});
```

---

### OpenAI

# [Python](#tab/python)
```python
from microsoft.opentelemetry import use_microsoft_opentelemetry

def token_resolver(agent_id, tenant_id):
    return "your-token"

use_microsoft_opentelemetry(
    enable_a365=True,
    a365_token_resolver=token_resolver,
    instrumentation_options={
        "openai_agents": {"enabled": True},
    },
)
```

# [Node.js](#tab/nodejs)
```javascript
import { useMicrosoftOpenTelemetry } from "@microsoft/opentelemetry";

const tokenResolver = (agentId, tenantId) => {
  return "your-token";
};

useMicrosoftOpenTelemetry({
  a365: {
    enabled: true,
    tokenResolver,
  },
  instrumentationOptions: {
    openaiAgents: { enabled: true },
  },
});
```

# [.NET](#tab/dotnet)
OpenAI and Azure OpenAI instrumentation is enabled by default. To disable it, set the instrumentation option explicitly.

```csharp
builder.UseMicrosoftOpenTelemetry(o =>
{
    o.Instrumentation.EnableOpenAIInstrumentation = false;
});
```

---

### Agent Framework

# [Python](#tab/python)
```python
from microsoft.opentelemetry import use_microsoft_opentelemetry

def token_resolver(agent_id, tenant_id):
    return "your-token"

use_microsoft_opentelemetry(
    enable_a365=True,
    a365_token_resolver=token_resolver,
    instrumentation_options={
        "agent_framework": {"enabled": True},
    },
)
```

# [Node.js](#tab/nodejs)
Agent Framework auto-instrumentation isn't supported for Node.js.

# [.NET](#tab/dotnet)
Agent Framework instrumentation is enabled by default. To disable it, set the instrumentation option explicitly.

```csharp
builder.UseMicrosoftOpenTelemetry(o =>
{
    o.Instrumentation.EnableAgentFrameworkInstrumentation = false;
});
```

---

### LangChain

# [Python](#tab/python)
```python
from microsoft.opentelemetry import use_microsoft_opentelemetry

def token_resolver(agent_id, tenant_id):
    return "your-token"

use_microsoft_opentelemetry(
    enable_a365=True,
    a365_token_resolver=token_resolver,
    instrumentation_options={
        "langchain": {"enabled": True},
    },
)
```

# [Node.js](#tab/nodejs)
```javascript
import { useMicrosoftOpenTelemetry } from "@microsoft/opentelemetry";

const tokenResolver = (agentId, tenantId) => {
  return "your-token";
};

useMicrosoftOpenTelemetry({
  a365: {
    enabled: true,
    tokenResolver,
  },
  instrumentationOptions: {
    langchain: { enabled: true },
  },
});
```

# [.NET](#tab/dotnet)
LangChain auto-instrumentation isn't listed for .NET.

---

## Manual instrumentation

Use manual instrumentation when automatic instrumentation doesn't describe the agent operation with enough detail. Manual scopes let an application describe common agent activities in a consistent way across languages.

| Scope | Use for |
| --- | --- |
| `InvokeAgentScope` | The start and completion of an agent invocation. |
| `ExecuteToolScope` | A tool call made by an agent. |
| `InferenceScope` | An AI model inference operation. |
| `OutputScope` | Output that must be recorded after the originating scope has already completed. |

Reuse the same request and agent identity values across scopes in a request so related telemetry can be correlated.

### Agent invocation

# [Python](#tab/python)
```python
from microsoft.opentelemetry.a365.core import (
    AgentDetails,
    Channel,
    InvokeAgentScope,
    InvokeAgentScopeDetails,
    Request,
    ServiceEndpoint,
)

agent_details = AgentDetails(
    agent_id="agent-456",
    agent_name="Email Assistant",
    agent_description="An AI agent powered by Azure OpenAI",
    agentic_user_id="auid-123",
    agentic_user_email="agent@contoso.com",
    agent_blueprint_id="blueprint-789",
    tenant_id="tenant-123",
)

request = Request(
    content="Please help me organize my emails",
    session_id="session-42",
    conversation_id="conv-xyz",
    channel=Channel(name="msteams"),
)

scope_details = InvokeAgentScopeDetails(
    endpoint=ServiceEndpoint(hostname="myagent.contoso.com", port=443),
)

with InvokeAgentScope.start(
    request=request,
    scope_details=scope_details,
    agent_details=agent_details,
) as scope:
    scope.record_input_messages(["Please help me organize my emails"])

    # Run the agent invocation.

    invoke_scope.record_output_messages(["I found 15 urgent emails."])
```

# [Node.js](#tab/nodejs)
```typescript
import { InvokeAgentScope } from "@microsoft/opentelemetry";
import type {
  AgentDetails,
  A365Request,
  InvokeAgentScopeDetails,
} from "@microsoft/opentelemetry";

const agentDetails: AgentDetails = {
  agentId: "agent-456",
  agentName: "Email Assistant",
  agentDescription: "An AI agent powered by Azure OpenAI",
  agentAUID: "auid-123",
  agentEmail: "agent@contoso.com",
  agentBlueprintId: "blueprint-789",
  tenantId: "tenant-123",
};

const request: A365Request = {
  content: "Please help me organize my emails",
  sessionId: "session-42",
  conversationId: "conv-xyz",
  channel: { name: "msteams" },
};

const scopeDetails: InvokeAgentScopeDetails = {
  endpoint: { host: "myagent.contoso.com", port: 443 },
};

const invokeScope = InvokeAgentScope.start(request, scopeDetails, agentDetails);

try {
  await invokeScope.withActiveSpanAsync(async () => {
    invokeScope.recordInputMessages(["Please help me organize my emails"]);

    // Run the agent invocation.

    invokeScope.recordOutputMessages(["I found 15 urgent emails."]);
  });
} catch (error) {
  invokeScope.recordError(error as Error);
  throw error;
} finally {
  invokeScope.dispose();
}
```

# [.NET](#tab/dotnet)
```csharp
using Microsoft.Agents.A365.Observability.Runtime.Tracing.Contracts;
using Microsoft.Agents.A365.Observability.Runtime.Tracing.Scopes;

var agentDetails = new AgentDetails(
    agentId: "agent-456",
    agentName: "Email Assistant",
    agentDescription: "An AI agent powered by Azure OpenAI",
    agenticUserId: "auid-123",
    agenticUserEmail: "agent@contoso.com",
    agentBlueprintId: "blueprint-789",
    tenantId: "tenant-123");

var request = new Request(
    content: "Please help me organize my emails",
    sessionId: "session-42",
    conversationId: "conv-xyz",
    channel: new Channel(name: "msteams"));

var scopeDetails = new InvokeAgentScopeDetails(
    endpoint: new Uri("https://myagent.contoso.com"));

using var invokeScope = InvokeAgentScope.Start(
    request: request,
    scopeDetails: scopeDetails,
    agentDetails: agentDetails);

invokeScope.RecordInputMessages(new[] { "Please help me organize my emails" });

// Run the agent invocation.

invokeScope.RecordOutputMessages(new[] { "I found 15 urgent emails." });
```

---

### Tool execution

# [Python](#tab/python)
```python
from microsoft.opentelemetry.a365.core import (
    ExecuteToolScope,
    ServiceEndpoint,
    ToolCallDetails,
    ToolType,
)

tool_details = ToolCallDetails(
    tool_name="email-search",
    arguments={"query": "from:manager@contoso.com"},
    tool_call_id="tool-call-456",
    description="Search emails by criteria",
    tool_type=ToolType.FUNCTION.value,
    endpoint=ServiceEndpoint(
        hostname="tools.contoso.com",
        port=8080,
        protocol="https",
    ),
)

with ExecuteToolScope.start(
    request=request,
    details=tool_details,
    agent_details=agent_details,
) as scope:
    result = search_emails(tool_details.arguments)
    scope.record_response(result)
```

# [Node.js](#tab/nodejs)
```typescript
import { ExecuteToolScope } from "@microsoft/opentelemetry";
import type { ToolCallDetails } from "@microsoft/opentelemetry";

const toolDetails: ToolCallDetails = {
  toolName: "email-search",
  arguments: JSON.stringify({ query: "from:manager@contoso.com" }),
  toolCallId: "tool-call-456",
  description: "Search emails by criteria",
  toolType: "function",
  endpoint: {
    host: "tools.contoso.com",
    port: 8080,
    protocol: "https",
  },
};

const scope = ExecuteToolScope.start(request, toolDetails, agentDetails);

try {
  await invokeScope.withActiveSpanAsync(async () => {
    const result = await searchEmails(toolDetails.arguments);
    scope.recordResponse(JSON.stringify(result));
  });
} catch (error) {
  scope.recordError(error as Error);
  throw error;
} finally {
  scope.dispose();
}
```

# [.NET](#tab/dotnet)
```csharp
var toolDetails = new ToolCallDetails(
    toolName: "email-search",
    arguments: "{\"query\": \"from:manager@contoso.com\"}",
    toolCallId: "tool-call-456",
    description: "Search emails by criteria",
    toolType: "function",
    endpoint: new Uri("https://tools.contoso.com:8080"));

using var scope = ExecuteToolScope.Start(
    request: request,
    details: toolDetails,
    agentDetails: agentDetails);

// Execute the tool.

scope.RecordResponse("{\"count\": 15}");
```

---

### Inference

# [Python](#tab/python)
```python
from microsoft.opentelemetry.a365.core import (
    InferenceCallDetails,
    InferenceOperationType,
    InferenceScope,
)

inference_details = InferenceCallDetails(
    operationName=InferenceOperationType.CHAT,
    model="gpt-4o-mini",
    providerName="azure-openai",
)

with InferenceScope.start(
    request=request,
    details=inference_details,
    agent_details=agent_details,
) as scope:
    scope.record_input_messages(["Summarize the following emails for me."])
    response = call_llm()
    scope.record_output_messages([response.text])
    scope.record_input_tokens(response.usage.input_tokens)
    scope.record_output_tokens(response.usage.output_tokens)
    scope.record_finish_reasons(["stop"])
```

# [Node.js](#tab/nodejs)
```typescript
import { InferenceOperationType, InferenceScope } from "@microsoft/opentelemetry";
import type { InferenceDetails } from "@microsoft/opentelemetry";

const inferenceDetails: InferenceDetails = {
  operationName: InferenceOperationType.CHAT,
  model: "gpt-4o-mini",
  providerName: "azure-openai",
};

const scope = InferenceScope.start(request, inferenceDetails, agentDetails);

try {
  await invokeScope.withActiveSpanAsync(async () => {
    scope.recordInputMessages(["Summarize the following emails for me."]);
    const response = await callLLM();
    scope.recordOutputMessages([response.text]);
    scope.recordInputTokens(response.usage.inputTokens);
    scope.recordOutputTokens(response.usage.outputTokens);
    scope.recordFinishReasons(["stop"]);
  });
} catch (error) {
  scope.recordError(error as Error);
  throw error;
} finally {
  scope.dispose();
}
```

# [.NET](#tab/dotnet)
```csharp
var inferenceDetails = new InferenceCallDetails(
    operationName: InferenceOperationType.Chat,
    model: "gpt-4o-mini",
    providerName: "Azure OpenAI");

using var scope = InferenceScope.Start(
    request: request,
    details: inferenceDetails,
    agentDetails: agentDetails);

scope.RecordInputMessages(new[] { "Summarize the following emails for me." });

// Call the model.

scope.RecordOutputMessages(new[] { "Here is your email summary." });
scope.RecordInputTokens(145);
scope.RecordOutputTokens(82);
scope.RecordFinishReasons(new[] { "stop" });
```

---

### Output

# [Python](#tab/python)
```python
from microsoft.opentelemetry.a365.core import OutputScope, Response, SpanDetails

# Capture this before exiting the originating InvokeAgentScope context.
parent_context = invoke_scope.get_span_context()
response = Response(
    messages=["Here is your organized inbox."],
)

with OutputScope.start(
    request=request,
    response=response,
    agent_details=agent_details,
    user_details=None,
    span_details=SpanDetails(parent_context=parent_context),
) as scope:
    pass
```

# [Node.js](#tab/nodejs)
```typescript
import { OutputScope } from "@microsoft/opentelemetry";
import type { A365SpanDetails, OutputResponse } from "@microsoft/opentelemetry";

// Capture this before disposing the originating InvokeAgentScope.
const parentContext = invokeScope.getSpanContext();
const response: OutputResponse = {
  messages: ["Here is your organized inbox."],
};

const scope = OutputScope.start(
  request,
  response,
  agentDetails,
  undefined,
  { parentContext } as A365SpanDetails
);

scope.dispose();
```

# [.NET](#tab/dotnet)
```csharp
// Capture this before disposing the originating InvokeAgentScope.
var parentContext = invokeScope.GetActivityContext();
var response = new Response(new[] { "Here is your organized inbox." });

using var scope = OutputScope.Start(
    request: request,
    response: response,
    agentDetails: agentDetails,
    spanDetails: new SpanDetails(parentContext: parentContext));
```

---

Product documentation should define any product-specific validation requirements for these scopes.

## Local validation

Local validation confirms that the application produces telemetry before a product-specific destination is validated. Use console output or a local OTLP endpoint to check that traces, metrics, and logs are created.

### Validate with a local OTLP endpoint

Configure the Distro to send telemetry to a local collector or another OTLP-compatible endpoint.

# [Python](#tab/python)
```bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
```

```python
from microsoft.opentelemetry import use_microsoft_opentelemetry

use_microsoft_opentelemetry()
```

# [Node.js](#tab/nodejs)
```bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
```

```typescript
import { useMicrosoftOpenTelemetry } from "@microsoft/opentelemetry";

useMicrosoftOpenTelemetry();
```

# [.NET](#tab/dotnet)
```csharp
builder.UseMicrosoftOpenTelemetry(o =>
{
    o.Exporters = ExportTarget.Otlp;
    o.OtlpEndpoint = new Uri("http://localhost:4317");
});
```

---

### Validate with local output

Use local output when you want to confirm instrumentation before sending telemetry to a remote destination.

# [Python](#tab/python)
```bash
export ENABLE_A365_OBSERVABILITY_EXPORTER=false
```

```python
from microsoft.opentelemetry import use_microsoft_opentelemetry

def token_resolver(agent_id, tenant_id):
    return "local-validation-token"

use_microsoft_opentelemetry(
    enable_a365=True,
    a365_token_resolver=token_resolver,
)

# Run instrumented application code.
```

# [Node.js](#tab/nodejs)
```bash
export ENABLE_A365_OBSERVABILITY_EXPORTER=false
```

```typescript
import {
  useMicrosoftOpenTelemetry,
  shutdownMicrosoftOpenTelemetry,
} from "@microsoft/opentelemetry";

const tokenResolver = (agentId, tenantId) => {
  return "local-validation-token";
};

useMicrosoftOpenTelemetry({
  a365: {
    enabled: true,
    tokenResolver,
  },
});

// Run instrumented application code.

await shutdownMicrosoftOpenTelemetry();
```

# [.NET](#tab/dotnet)
```csharp
builder.UseMicrosoftOpenTelemetry(o =>
{
    o.Exporters = ExportTarget.Console;
});
```

---

Review the local output for spans from expected sources, such as HTTP requests, OpenAI or Azure OpenAI calls, agent invocation scopes, tool execution scopes, or inference scopes. Destination-specific validation belongs in the product documentation for that destination.

## Manually set up authentication

When you use the Agent 365 exporter, you must provide a mechanism to supply an authentication token. The token resolver works per export batch by using the agent ID and tenant ID from the active baggage context. The distro supports two approaches.

Tip

If you're building agents with the [Microsoft 365 Agents SDK](/en-us/microsoft-365/agents-sdk/), see [Observability Authentication Setup for Agent SDK](observability-authentication-setup) for step-by-step instructions on configuring OBO and S2S token acquisition for both agentic and non-agentic agents.

### Manual token resolver

Use a manual resolver when you acquire tokens outside the Agent Framework pipeline, when you're building non-Agent Framework apps, or when you use service-to-service (S2S) authentication (client credentials flow). Agents can generate a token themselves, for example by using Microsoft Authentication Library (MSAL) or any other token acquisition method, but they need to ensure the token has the correct observability scope (`api://9b975845-388f-4429-889e-eab1ef63949c/Agent365.Observability.OtelWrite`).

Note

For service-to-service (S2S) authentication, you must use this manual token resolver approach. The agentic token cache only supports on-behalf-of (OBO) auth flows.

The following examples show the **OBO (on-behalf-of)** token resolver pattern — the agent acquires a user token via the agentic auth handler and exchanges it for an observability-scoped token. For **S2S (service-to-service)** examples and a comparison of OBO vs S2S authentication, see [Observability Authentication Setup for Agent SDK](observability-authentication-setup).

# [Python](#tab/python)
The resolver must be **synchronous**. Acquire the token in your async activity handler (or via MSAL) and cache it for the resolver.

```python
from microsoft.opentelemetry import use_microsoft_opentelemetry
from microsoft.opentelemetry.a365.runtime import get_observability_authentication_scope

_cached_token: str | None = None

def my_token_resolver(agent_id: str, tenant_id: str) -> str | None:
    return _cached_token

use_microsoft_opentelemetry(enable_a365=True, a365_token_resolver=my_token_resolver)

@AGENT_APP.activity("message", auth_handlers=["AGENTIC"])
async def on_message(context: TurnContext, _state: TurnState):
    global _cached_token
    _cached_token = await AGENT_APP.auth.exchange_token(
        context,
        scopes=get_observability_authentication_scope(),
        auth_handler_id="AGENTIC",
    )
```

# [Node.js](#tab/nodejs)
```typescript
import { useMicrosoftOpenTelemetry } from "@microsoft/opentelemetry";
import { TurnState, AgentApplication, TurnContext, MemoryStorage } from '@microsoft/agents-hosting';
import { ActivityTypes } from '@microsoft/agents-activity';

useMicrosoftOpenTelemetry({
  a365: {
    enabled: true,
    tokenResolver: (agentId: string, tenantId: string, authScopes?: string[]) =>
      myTokenService.getToken(agentId, tenantId),
  },
});

export class A365Agent extends AgentApplication<TurnState> {
  isApplicationInstalled: boolean = true;
  termsAndConditionsAccepted: boolean = true;
  agentName = 'A365 Agent';
  authHandlerName = 'agentic';

  constructor() {
    const useAgenticAuth = process.env.USE_AGENTIC_AUTH === 'true';

    super({
      storage: new MemoryStorage(),
      ...(useAgenticAuth && {
        authorization: {
          agentic: {
            type: 'agentic',
          }
        }
      })
    });

    this.onActivity(ActivityTypes.Message, async (context: TurnContext, state: TurnState) => {
      await this.handleAgentMessageActivity(context, state);
    });
  }

  async handleAgentMessageActivity(turnContext: TurnContext, _state: TurnState): Promise<void> {
    if (process.env.USE_AGENTIC_AUTH !== 'true') {
      console.log('[A365Agent] Authorization not configured, skipping observability token preload');
      return;
    }

    const agentId = turnContext?.activity?.recipient?.agenticAppId ?? '';
    const tenantId = turnContext?.activity?.recipient?.tenantId ?? '';

    // Acquire auth token via OBO exchange
    const authToken = await this.authorization.exchangeToken(turnContext, 'agentic', {
      scopes: ['api://9b975845-388f-4429-889e-eab1ef63949c/Agent365.Observability.OtelWrite']
    });

    // Cache the token so it can be returned by the token resolver
    myTokenService.set(agentId, tenantId, authToken?.token || '');
  }
}
```

# [.NET](#tab/dotnet)
```csharp
using Microsoft.OpenTelemetry;

builder.UseMicrosoftOpenTelemetry(o =>
{
    o.Exporters = ExportTarget.Agent365;
    o.Agent365.Exporter.TokenResolver = async (agentId, tenantId) =>
    {
        return await MyTokenService.GetTokenAsync(agentId, tenantId);
    };
});
```

When you set `TokenResolver` explicitly, the auto DI token cache isn't registered — your resolver is used instead.

---

### Agentic token cache with Agent Framework apps

For Agent Framework apps that use on-behalf-of (OBO) authentication, the distro automatically registers `IExporterTokenCache<AgenticTokenStruct>` via DI when you don't set a custom `TokenResolver`. Your agent calls `RegisterObservability()` at runtime to supply credentials, and the cache handles token acquisition and refresh.

Note

This approach only supports on-behalf-of (OBO) auth flows. For service-to-service (S2S) authentication, use the manual token resolver instead.

# [Python](#tab/python)
```python
from microsoft.opentelemetry import use_microsoft_opentelemetry
from microsoft.opentelemetry.a365.hosting.token_cache_helpers import AgenticTokenCache, AgenticTokenStruct
from microsoft.opentelemetry.a365.runtime import get_observability_authentication_scope

token_cache = AgenticTokenCache()

_cached_tokens: dict[tuple[str, str], str | None] = {}

# Keep the sync resolver side-effect free; refresh the cache in the async request handler.
def sync_token_resolver(agent_id: str, tenant_id: str) -> str | None:
    return _cached_tokens.get((agent_id, tenant_id))

use_microsoft_opentelemetry(enable_a365=True, a365_token_resolver=sync_token_resolver)

@AGENT_APP.activity("message", auth_handlers=["AGENTIC"])
async def on_message(context: TurnContext, _state: TurnState):
    agent_id = context.activity.recipient.id
    tenant_id = context.activity.recipient.tenant_id
    token_cache.register_observability(
        agent_id=agent_id,
        tenant_id=tenant_id,
        token_generator=AgenticTokenStruct(
            authorization=AGENT_APP.auth,
            turn_context=context,
        ),
        observability_scopes=get_observability_authentication_scope(),
    )
    _cached_tokens[(agent_id, tenant_id)] = await token_cache.get_observability_token(
        agent_id, tenant_id,
    )
```

# [Node.js](#tab/nodejs)
Use `configureA365Hosting` to register the A365 middleware on the adapter. This middleware handles baggage and token plumbing automatically.

```typescript
import { configureA365Hosting } from "@microsoft/opentelemetry";

configureA365Hosting(adapter, {
  enableBaggage: true,
  enableOutputLogging: false,
});
```

Set `enableOutputLogging: false` if response content shouldn't be captured as span attributes.

# [.NET](#tab/dotnet)
```csharp
// Program.cs — no TokenResolver needed
builder.UseMicrosoftOpenTelemetry(o =>
{
    o.Exporters = ExportTarget.Agent365;
    // IExporterTokenCache<AgenticTokenStruct> is auto-registered via DI
});
```

In your agent class, call `RegisterObservability()` on each turn:

```csharp
using Microsoft.Agents.A365.Observability.Hosting.Caching;
using Microsoft.Agents.A365.Observability.Runtime.Common;

public class MyAgent : AgentApplication
{
    private readonly IExporterTokenCache<AgenticTokenStruct> _agentTokenCache;

    public MyAgent(AgentApplicationOptions options,
        IExporterTokenCache<AgenticTokenStruct> agentTokenCache) : base(options)
    {
        _agentTokenCache = agentTokenCache;
    }

    protected async Task MessageActivityAsync(
        ITurnContext turnContext, ITurnState turnState, CancellationToken cancellationToken)
    {
        _agentTokenCache.RegisterObservability(
            turnContext.Activity.Recipient.AgenticAppId,
            turnContext.Activity.Recipient.TenantId,
            new AgenticTokenStruct(
                userAuthorization: UserAuthorization,
                turnContext: turnContext,
                authHandlerName: "AGENTIC"),
            EnvironmentUtils.GetObservabilityAuthenticationScope());
    }
}
```

---

## Store validation attributes

For successful store validation, your agent must implement `InvokeAgentScope`, `InferenceScope`, and `ExecuteToolScope`. Each scope corresponds to a span operation in the canonical schema:

| SDK scope | Span operation | Universal reference code |
| --- | --- | --- |
| `InvokeAgentScope` | `invoke_agent` | `IA` |
| `ExecuteToolScope` | `execute_tool` | `ET` |
| `InferenceScope` | `chat` | `CH` |
| `OutputScope` | `output_messages` | `OM` |

For the full per-scope required and optional attribute lists - including the per-attribute semantics, value-picking guidance, and which attributes are queryable through Microsoft Defender advanced hunting - see [Agent 365 observability attribute reference](observability-attribute-reference). The **Applies to** column identifies which scope each attribute belongs to, and the **Required** column distinguishes mandatory (`M`) from optional (`O`) attributes.

## Test your agent with observability

After implementing observability, verify that telemetry is being captured:

1. Go to `https://admin.cloud.microsoft/#/agents/all`.
2. Select your agent, and then select **Activity**.
3. Verify that sessions and tool calls appear.

## Sample applications and advanced configuration

For working samples and advanced configuration options, see the GitHub repositories for each language:

- [Python](https://github.com/microsoft/opentelemetry-distro-python/blob/main/A365_DOCUMENTATION.md)
- [JavaScript](https://github.com/microsoft/opentelemetry-distro-javascript/blob/main/A365_DOCUMENTATION.md)
- [.NET](https://github.com/microsoft/opentelemetry-distro-dotnet/blob/main/docs/agent365-getting-started.md)

## Troubleshooting

This section describes common problems when implementing and using the Microsoft OpenTelemetry Distro with Agent 365.

Tip

[Agent 365 Troubleshooting Guide](troubleshooting) contains high-level troubleshooting recommendations, best practices, and links to troubleshooting content for each part of the Agent 365 development lifecycle.

### Observability data doesn't appear

**Symptoms:**

- Agent is running
- No telemetry in admin center
- Can't see agent activity

**Root cause:**

- Agent 365 export isn't enabled
- Configuration errors
- Token resolver problems

**Solutions:** Try the following steps to resolve the problem:

- **Verify Agent 365 export is enabled**

    You must explicitly enable the Agent 365 exporter. When you don't set it, the distro might fall back to a console exporter or export nothing. Enable it in code:

# [Python](#tab/python)
```python
    from microsoft.opentelemetry import use_microsoft_opentelemetry
    
    use_microsoft_opentelemetry(
        enable_a365=True,
        a365_enable_observability_exporter=True,
        a365_token_resolver=my_token_resolver,
    )
    ```

Or set the environment variable:

    ```bash
    export ENABLE_A365_OBSERVABILITY_EXPORTER=true
    ```

Note

`ENABLE_A365_OBSERVABILITY_EXPORTER` is a secondary toggle that only takes effect when `enable_a365=True` is set in code. You can also control it via the `a365_enable_observability_exporter` kwarg.

# [Node.js](#tab/nodejs)
```typescript
    useMicrosoftOpenTelemetry({
      a365: { enabled: true },
    });
    ```

Or set the environment variable:

    ```bash
    ENABLE_A365_OBSERVABILITY_EXPORTER=true
    ```

Note

`ENABLE_A365_OBSERVABILITY_EXPORTER` is a secondary toggle that only takes effect when `a365` options are provided in code. It can't activate the A365 exporter on its own.

# [.NET](#tab/dotnet)
```csharp
    builder.UseMicrosoftOpenTelemetry(o =>
    {
        o.Exporters = ExportTarget.Agent365;
        o.Agent365.Exporter.TokenResolver = async (agentId, tenantId) =>
            await myTokenService.GetTokenAsync(agentId, tenantId);
    });
    ```

---

- **Check token resolver configuration**

    The exporter requires a valid token resolver that returns a Bearer token for each export request. If the token resolver is missing or returns `null`, the export is silently skipped.
- **Enable console export and check for telemetry locally**

    Add a console exporter to verify telemetry is being generated before it reaches the Agent 365 endpoint:

# [Python](#tab/python)
```python
    use_microsoft_opentelemetry(enable_a365=True, enable_console=True)
    ```

# [Node.js](#tab/nodejs)
```typescript
    useMicrosoftOpenTelemetry({ enableConsoleExporters: true });
    ```

# [.NET](#tab/dotnet)
```csharp
    builder.UseMicrosoftOpenTelemetry(o =>
    {
        o.Exporters = ExportTarget.Agent365 | ExportTarget.Console;
    });
    ```

---

- **Enable verbose logging**

# [Python](#tab/python)
```python
    import logging
    
    logging.basicConfig(level=logging.DEBUG)
    ```

# [Node.js](#tab/nodejs)
Set `A365_OBSERVABILITY_LOG_LEVEL` to `info` or `warn` to surface internal A365 exporter diagnostics:

    ```bash
    A365_OBSERVABILITY_LOG_LEVEL=info
    ```

# [.NET](#tab/dotnet)
Internal components log via `ILoggerFactory` from DI. In ASP.NET Core apps, logging flows through the app's configured pipeline automatically. For console apps, wire it up explicitly:

    ```csharp
    builder.Services.AddLogging(logging => logging.AddConsole());
    ```

---

- **Check logs for export errors**

    Use the [`az webapp log tail` command](/en-us/cli/azure/webapp/log#az-webapp-log-tail) to search logs for observability-related errors:

    ```powershell
    az webapp log tail --name <your-app-name> --resource-group <your-resource-group> | Select-String "observability"
    ```

### Missing tenant ID or agent ID — spans skipped

**Symptoms:** The system silently drops spans and never exports them. Some platforms log a count of skipped spans or a message such as `No spans with tenant/agent identity found`. Others drop them without logging.

**Resolution:**

- Before export, the distro partitions spans by tenant and agent identity. Spans that lack either a tenant ID or agent ID are dropped and never sent to the service.
- Ensure `BaggageBuilder` is set up with the tenant ID and agent ID before creating spans. These values propagate through the OpenTelemetry context and attach to all spans created within the baggage scope. For the platform-specific API, see Baggage attributes.
- If you're using the baggage middleware or turn context helper from the hosting integration package, confirm the `TurnContext` activity has a valid recipient with agent identity.

### Token resolution failure — export skipped or unauthorized

**Symptoms:** The token resolver returns `null` or throws an error. Depending on the platform, the export is either skipped entirely or fails with HTTP 401.

**Resolution:**

- The token resolver is required. If it's missing, the exporter throws an error on startup. Verify that a token resolver is provided and returns a valid Bearer token.
- Make sure the correct tenant ID and agent ID are passed to `BaggageBuilder`, because these values are forwarded to the token resolver.
- For Azure-hosted agents, verify the Managed Identity has the required API permission for the observability scope.
- For .NET apps using the Agent Framework hosting package, token exchange is handled automatically via DI. If tokens are missing, confirm `Microsoft.Agents.A365.Observability.Hosting` is installed and registered.

### HTTP 401 Unauthorized

**Symptoms:** Export fails with HTTP 401. The exporter doesn't retry this error.

**Resolution:**

- Verify the token audience matches the observability endpoint scope.
- Check that the token resolver isn't returning a delegated user token, a token for an incorrect audience, or an expired token.

### HTTP 403 Forbidden

**Symptoms:** Export fails with HTTP 403. The exporter doesn't retry this error.

**Root cause:** An HTTP 403 error can have different causes. Check the following resolutions in order.

**Resolution:**

- **Missing license** — Verify that your tenant has one of the following licenses assigned in [Microsoft 365 admin center](https://admin.cloud.microsoft/?source=applauncher#/homepage):

    - **Test - Microsoft 365 E7**
    - **Microsoft 365 E7**
    - **Microsoft Agent 365 Frontier**
- **Missing `Agent365.Observability.OtelWrite` permission** — Grant the permission to your identity (Managed Identity or app registration). Without it, telemetry export fails with HTTP 403.

#### Grant the permission

Use either of the these options:

- **Agent 365 CLI**

    Requires a Global Administrator account; run from the agent project directory containing `a365.config.json`, or use `--agent-name`

    ```bash
    a365 setup permissions bot
    ```

    Or, without a config file:

    ```bash
    a365 setup permissions bot --agent-name "<agent-name>"
    ```
- **Entra Portal**

    No config files required; requires Global Administrator access to the blueprint app registration.

    1. Go to **Entra portal** &gt; **App registrations** &gt; select your Blueprint app.
    2. Go to **API permissions** &gt; **Add a permission** &gt; **APIs my organization uses** &gt; search for `9b975845-388f-4429-889e-eab1ef63949c`.
    3. Select **Delegated permissions** &gt; check `Agent365.Observability.OtelWrite` &gt; **Add permissions**.
    4. Repeat steps 2–3, this time select **Application permissions** &gt; check `Agent365.Observability.OtelWrite` &gt; **Add permissions**.
    5. Click **Grant admin consent** and confirm.

    Both `Agent365.Observability.OtelWrite` (Delegated) and `Agent365.Observability.OtelWrite` (Application) should show `Granted` status.

### HTTP 429 or 5xx errors - Transient errors

**Symptoms:** Export fails with a transient HTTP status code such as 429 or 5xx.

**Resolution:**

- These errors are usually transient and resolve on their own. The Python and JavaScript distros automatically retry on HTTP 408, 429, and 5xx status codes. The .NET distro doesn't retry automatically.
- If errors persist, check the service health dashboard.
- Consider reducing export frequency by increasing the scheduled delay between batches or the max export batch size. For Python and JavaScript, use the relevant `exporterOptions` or `a365_*` parameters documented in the GitHub repositories. For .NET, use `o.Agent365.Exporter.ScheduledDelayMilliseconds` and `o.Agent365.Exporter.MaxExportBatchSize`.

### Export timeout

**Symptoms:** Export attempts time out.

**Resolution:**

- Check network connectivity to the observability endpoint.
- The default HTTP request timeout is 30 seconds across all platforms. If timeouts occur frequently, increase the timeout value in your exporter options:

# [Python](#tab/python)
```python
    use_microsoft_opentelemetry(
        enable_a365=True,
        a365_token_resolver=my_token_resolver,
        # No direct timeout kwarg — set via environment variable or exporterOptions if supported
    )
    ```

See the [Python repository](https://github.com/microsoft/opentelemetry-distro-python) for the full list of `a365_*` options.

# [Node.js](#tab/nodejs)
```typescript
    useMicrosoftOpenTelemetry({
      a365: {
        enabled: true,
        tokenResolver: myTokenResolver,
        httpRequestTimeoutMilliseconds: 60000,
      },
    });
    ```

# [.NET](#tab/dotnet)
```csharp
    builder.UseMicrosoftOpenTelemetry(o =>
    {
        o.Exporters = ExportTarget.Agent365;
        o.Agent365.Exporter.ExporterTimeoutMilliseconds = 60000;
    });
    ```

---

### Export succeeds but telemetry doesn't appear in Defender or Purview

**Symptoms:** Logs show a successful export (HTTP 200) but telemetry isn't visible in Microsoft Defender or Microsoft Purview.

**Resolution:**

- Verify that you meet the prerequisites for viewing exported logs:
    - **Microsoft Purview**: Auditing must be turned on for your organization. See [Turn auditing on or off](/en-us/purview/audit-log-enable-disable#turn-on-auditing).
    - **Microsoft Defender**: Advanced hunting must be configured to access the `CloudAppEvents` table. See [CloudAppEvents table in the advanced hunting schema](/en-us/defender-xdr/advanced-hunting-cloudappevents-table).
- Telemetry can take several minutes to populate after a successful export. Wait before investigating further.
- Verify that spans contain valid `microsoft.tenant.id` and `gen_ai.agent.id` attributes. Missing identity attributes cause spans to be dropped server-side even if the HTTP export returns 200.