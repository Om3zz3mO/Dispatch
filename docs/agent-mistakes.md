| 2026-12-14 | Claude (chat) | Wrote `reply(status, **content)` and called it with `status=` as a keyword: duplicate argument, every request would have been a 500 | mypy, before the tests ran | Run `scripts/agent/check.sh` before trusting generated code; helper functions with `**kwargs` take positional-only parameters |

the reply(status, **content) call that would have failed on every request, caught by mypy;
the empty webhook secret that the gateway would have accepted, caught while reviewing the setup steps and not by any test, which is why the test was added afterwards.