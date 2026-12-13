## Code

- Make code self-explanatory, with minimal or no comments, however heavily the
  surrounding code is commented
- TypeScript: aim for correct types without `any` or typecasts; let return
  types be inferred
- Nest ifs or use ternaries instead of early returns

## Tests

- Several agents often share this machine, so keep test and typecheck runs
  small
- While iterating, run only the tests for the files you touched, or the repo's
  changed-files mode (e.g. `vitest --changed main`)
- Run the full suite and typecheck once, at the end, before handing work back
- In a subagent brief, repeat this rule

## Writing

- Use bullet lists, not numbered ones, in markdown and tests

## Git

- I open PRs myself
- Work on a short-lived worktree branch that lands on main as a fast-forward

## Subagents

- Launch subagents on sonnet for searches, file reads and mechanical edits;
  keep opus or fable for design, review and hard debugging
