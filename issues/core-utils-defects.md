# Core utilities: defects found by the cleanup audit

Found by the audit of `core/src/Utils` in the [code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/core-utils.md)). All three are fixed in #1511, for 0.9.

 * **`Reflection.GetAttribute` reports "does not have any attributes" for a member with two.**
 * **`MemberBinder.Method (Type, string)` rethrows `InnerException` with `throw exn.InnerException`**,
   losing its stack trace. `ExceptionDispatchInfo` exists on net472.
 * **`DocumentationExtensions`: a documentation file with no `<members>` logs at Info**, while a
   missing file logs a warning.
