# Formatters for the C#, Java and Arduino doc examples

The C, C++, Python, Lua and JavaScript doc examples are formatted and linted at 76 columns, the
width of a rendered code block. The C# and Java examples, and `ConnectingArduino.ino`, are
compile-checked but have no formatter, so their 76-column wrapping is kept by hand.

* Java: a format or checkstyle test over `doc/src/scripts/**/*.java`, with a 76-column limit.
  The client's `java_checkstyle_test` uses Google checks at 100.
* C#: `dotnet format` with an `.editorconfig` for the examples, or another C# formatter that
  runs under Bazel. The examples use Mono style, so the formatter must express it.
* Arduino: clang-format over the `.ino` with the C examples' config.

Each check goes in `//doc:lint`, with the examples reformatted in the same PR.
