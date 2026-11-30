# Core utilities: defects found by the cleanup audit

Found by the audit of `core/src/Utils` in the [code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/core-utils.md)). Each is small and needs its own fix.

 * **`Text.IsValidTruncatedUTF8` rejects data ending in a byte below 0x20.** The range check
   `(startByte & TWO_BYTE_MASK) == 0` is true for 0x00 to 0x1F, so a fragment ending in `\n`
   fails. The `THREE_BYTE` and `FOUR_BYTE` checks after it can never trigger. A fragmented
   WebSockets text message then closes with 1007 in place of 1003. Low impact: text messages
   are rejected either way.
 * **`Reflection.GetAttribute` reports "does not have any attributes" for a member with two.**
 * **`MemberBinder.Method (Type, string)` rethrows `InnerException` with `throw exn.InnerException`**,
   losing its stack trace. `ExceptionDispatchInfo` exists on net472.
 * **`DocumentationExtensions`: a documentation file with no `<members>` logs at Info**, while a
   missing file logs a warning.
