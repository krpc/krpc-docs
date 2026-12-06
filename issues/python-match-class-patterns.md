# Server side functions: class patterns in Python `match`

**Status:** done, by [PR #1466](https://github.com/krpc/krpc/pull/1466). An or-pattern of
classes tests them without narrowing, and an `as` name keeps the subject's class, narrowed in the
case.

The Python function compiler compiles `match` with the simple patterns only, as
[switch.md](../design/server-side-functions/switch.md) records. A class pattern is a compile
error, "class patterns are not supported":

```python
def area(shape: TestService.Shape) -> float:
    match shape:
        case TestService.Circle():
            return shape.radius * shape.radius * 3.14
        case _:
            return 0.0
```

Inheritance ([protocol/inheritance.md](../design/protocol/inheritance.md)) adds
`Expression.IsInstance`, and the compiler already compiles `isinstance` to it, with the name
narrowed in the `if` body. A class pattern needs the same two things:

* **Test.** `case Circle():` compiles to `IsInstance(subject, Circle)`. A class that is not a
  service class is a compile error.
* **Narrowing.** The subject, when it is a name, takes the pattern's class in the case body, under
  the narrowing rules `isinstance` follows. `case Circle() as c:` binds `c` with the class.

Positional and keyword sub-patterns, `case Circle(radius=r)`, stay a compile error: a service class
has no `__match_args__`, and a keyword pattern needs a property read per case. Revisit them on
request.

Tests: a class pattern that matches a derived class, its base and neither, in the tests that
cover `isinstance` in server side functions.

Labels: `feature`, `client`, `python`.
