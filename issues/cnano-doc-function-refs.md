# C-nano API docs: function and macro references from another type do not link

The C-nano API pages turn most `:func:` and `:macro:` references into plain text. Both
documentation sites hide the warnings: `doc/conf.py.tmpl` and `experimental/ksa/doc/conf.py`
ignore every `c:func` and `c:macro` reference in `nitpick_ignore_regex`. The ignore also
hides broken references in the hand-written pages, such as `doc/src/cnano.rst`.

## Cause

`docgen/cnano.tmpl` documents a class's functions and an enumeration's or structure's macros
inside the `.. type::` that declares it. The C domain scopes a nested declaration to that type,
so `krpc_SpaceCenter_Vessel_Name` is declared as
`krpc_SpaceCenter_Vessel_t.krpc_SpaceCenter_Vessel_Name`. An unqualified reference resolves
only from inside the same type. Every reference from another type's block, from the top level
of a page, or from another page fails.

A minimal project with Sphinx 9.1 reproduces it:

```rst
.. c:type:: krpc_A_t

   .. c:function:: int krpc_A_Get(int x)

   Resolves: :c:func:`krpc_A_Get`

Fails: :c:func:`krpc_A_Get`. Resolves: :c:func:`krpc_A_t.krpc_A_Get`.
```

`CnanoDomain.ref` already qualifies a structure field this way, as `krpc_<Struct>_t.<field>`.

## Fix

1. Make the references resolve. Either:
   * `CnanoDomain.ref` qualifies a function or macro with the type it is documented under, and
     the reference shows the bare name, as `` :func:`name <krpc_A_t.name>` ``. Service-level
     procedures stay unqualified.
   * `cnano.tmpl` declares the members at the top level, after the type. The page keeps its
     layout through the content, and the targets need no qualification.
2. Remove the `c:func` and `c:macro` entries from `nitpick_ignore_regex` on both sites. Fix the
   broken references the build then reports, in the generated and the hand-written pages.
3. The KSA site references `KRPC` service functions such as `krpc_KRPC_Type_ClassTypeById`,
   which it does not document. List those in its `nitpick_ignore`, as it lists the client types.

Labels: `bug`, `docs`, `tools`.
