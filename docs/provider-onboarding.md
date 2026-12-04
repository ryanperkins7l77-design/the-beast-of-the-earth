# Provider onboarding and zero-cost gates

Do not register accounts using someone else's identity, bypass login, purchase credits or enable billing. Use authorized provider accounts only. All credentials belong in protected server-side environment variables, never GitHub source, prompts or logs.

| Provider | Credential variable | Setup portal |
|---|---|---|
| Groq | GROQ_API_KEY | https://console.groq.com/keys |
| Cloudflare | CLOUDFLARE_API_KEY (scoped API token), CLOUDFLARE_ACCOUNT_ID | https://dash.cloudflare.com/ |
| SambaNova | SAMBANOVA_API_KEY | https://cloud.sambanova.ai/ |
| NVIDIA | NVIDIA_API_KEY | https://build.nvidia.com/ |
| Cohere | COHERE_API_KEY | https://dashboard.cohere.com/ |
| Cerebras | CEREBRAS_API_KEY | https://cloud.cerebras.ai/ |
| SiliconFlow | SILICONFLOW_API_KEY | https://cloud.siliconflow.com/ |
| Hyperbolic | HYPERBOLIC_API_KEY | https://app.hyperbolic.xyz/ |
| Pollinations | POLLINATIONS_API_KEY | https://enter.pollinations.ai/ |

Each direct adapter also needs PREFIX_FREE_MODEL and PREFIX_FREE_ONLY_VERIFIED=1. Set the latter only after verifying the exact model, account and hard zero-spend limit; the flag itself does not enforce a billing cap. Leave disabled if eligibility is unclear. Check terms for automated/commercial use. Test with a single public synthetic prompt, then record success, quota and provider status. Never send confidential data to external models. Use shared quota reservations before concurrent workloads.

OpenRouter and Gemini retain their existing routes. Consider Hugging Face only if a genuinely nonbillable authorized route is available; Mistral direct free mode does not currently permit API inference. Do not count model families twice as unique models, or count adapters as connected providers. Keep unverified changes on the integration branch until tests and protected preview verification pass.
