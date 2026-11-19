using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.Loader;

// Usage: dump <game dir> [type name...]
// Prints the members of each named type in the game's KSA.dll, or of every type when none is named.
// Loads the assembly by reflection only, so the game does not run.
var dir = args[0];
var ctx = new AssemblyLoadContext("ksa", false);
ctx.Resolving += (c, name) => {
    var path = Path.Combine(dir, name.Name + ".dll");
    return File.Exists(path) ? c.LoadFromAssemblyPath(path) : null;
};
var asm = ctx.LoadFromAssemblyPath(Path.Combine(dir, "KSA.dll"));
Type[] types;
try { types = asm.GetTypes(); } catch (ReflectionTypeLoadException e) { types = e.Types.Where(t => t != null).ToArray(); }
var names = args.Skip(1).ToHashSet();
const BindingFlags all = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance |
    BindingFlags.Static | BindingFlags.DeclaredOnly;
string Params(MethodBase m) => string.Join(", ", m.GetParameters().Select(x => x.ParameterType.Name + " " + x.Name));
foreach (var t in types.OrderBy(t => t.FullName, StringComparer.Ordinal)) {
    if (names.Count > 0 ? !names.Contains(t.Name) && !names.Contains(t.FullName) : t.FullName.Contains('<'))
        continue;
    Console.WriteLine("== " + t.FullName + (t.BaseType != null ? " : " + t.BaseType.Name : ""));
    foreach (var m in t.GetMembers(all).OrderBy(m => m.Name, StringComparer.Ordinal)) {
        try {
            switch (m) {
            case FieldInfo f: Console.WriteLine("  field " + f.FieldType.Name + " " + f.Name); break;
            case PropertyInfo p: Console.WriteLine("  prop " + p.PropertyType.Name + " " + p.Name); break;
            case MethodInfo mi when !mi.IsSpecialName:
                Console.WriteLine("  method " + mi.ReturnType.Name + " " + mi.Name + "(" + Params(mi) + ")"); break;
            case ConstructorInfo ci: Console.WriteLine("  ctor (" + Params(ci) + ")"); break;
            }
        } catch (Exception e) {
            Console.WriteLine("  ? " + m.Name + " " + e.GetType().Name);
        }
    }
}
