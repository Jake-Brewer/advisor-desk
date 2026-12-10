# Decisions

| Choice                                  | Instead of                      | Why                                            | In production                                  |
|-----------------------------------------|---------------------------------|------------------------------------------------|------------------------------------------------|
| One plugin, thin folder per firm        | A copy per firm                 | A fix ships once                               | Versioned releases; each firm pins a version   |
| Own MCP server with a few narrow tools  | A general connector             | Less context, less reach, easy to test         | Hosted server over HTTP, per-user OAuth        |
| Scopes checked in the server            | Trusting the prompt             | The credential is the real limit               | The identity provider issues the scopes        |
| Hook that denies or asks before a write | An instruction in the skill     | Runs every time, whatever the model decides    | Same, plus managed settings users can't turn off |
| Specialists with restricted tools       | One agent with everything       | A fooled reader can't write                    | Same                                           |
| Drift computed in code                  | The model doing arithmetic      | Numbers must match the source                  | Same                                           |
| Identifiers masked in the server        | Asking the model not to show them | The model never receives them                | Data classification and tokenization           |
| Registry check in the test script       | Remembering to register         | Unreviewed assets fail the check               | An owned registry with review dates            |
| Unit tests and evals                    | Trying it by hand               | Repeatable before each release                 | Many more cases, run in CI                     |
| Fake data by default                    | Requiring accounts to run it    | Tests and evals run anywhere                   | Vendor sandboxes first, read only              |
| Same tools, backend chosen by a setting | New tools for each system       | Skills, hook and evals don't change            | Per-firm connector config                      |
| Salesforce OAuth with PKCE              | A stored password or secret     | Nothing secret ships with the plugin           | Per-user sign-in, read-only permission set     |
| Snowflake service user and one-table role | Your own admin login          | The database refuses writes                    | Key rotation, network policy, row policies     |
| Per-firm acceptance checks gate release | One test run for everyone       | A change can be fine for one firm, not another | Each firm signs off its own checks             |
| No default firm                         | Falling back to the first one   | Wrong firm's data is worse than an error       | Tenant comes from the signed-in identity       |
| Allow list of tools in the session      | Blocking known risky tools      | Connectors add tools nobody listed             | Managed settings users can't turn off          |
