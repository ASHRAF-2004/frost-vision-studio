# Fix workflow

- Before changing code to fix a reported problem, create a GitHub issue or reuse
  an existing matching issue. This is the owner's standing instruction.
- Record observed and expected behavior, relevant evidence, and verification
  steps. Link the issue in the fix commit or pull request.
- Add verification results and the published version to the issue. Close it
  only after the tracked fix is implemented and verified; keep unresolved
  hardware or setup requirements explicit.
- Never install the original manufacturer screen application. Preserve the
  bounded renderer/media lifecycle and keep temperature display separate from
  fan/pump control. Do not change cooling controls based on missing readings.
