using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Mono.Cecil;
using Mono.Cecil.Cil;

// Build-time, version-scoped candidate correction. Never run inside the application.
// Source-equivalent change to OpenSilver 3.3.3 Image.cs (MIT):
// protected internal override void INTERNAL_OnDetachedFromVisualTree() {
//     base.INTERNAL_OnDetachedFromVisualTree();
//     INTERNAL_HtmlDomManager.RemoveFromGlobalStore(_imageDiv);
// }
// Preserve the existing Image field and Unloaded ordering. No runtime reflection,
// no sweeping live registries, no alteration of signing or other methods.
if (args.Length != 1) throw new ArgumentException("Exact isolated OpenSilver.dll required");
string path = Path.GetFullPath(args[0]);
string hash(string p) => Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(p))).ToLowerInvariant();
string inputHash = hash(path);
using var assembly = AssemblyDefinition.ReadAssembly(path, new ReaderParameters { InMemory = true });
var module = assembly.MainModule;
void Require(bool condition, string detail) { if (!condition) throw new InvalidOperationException(detail); }
Require(inputHash == "d5343d7c2cfb102a2ab0608a107e93feae486f2472a139131260d6c6db98fec1", "Unreviewed OpenSilver package bytes");
Require(assembly.Name.Name == "OpenSilver" && assembly.Name.Version == new Version(3,3,3,0),
    "Unexpected OpenSilver identity " + assembly.Name.FullName);
Require(!assembly.Name.HasPublicKey, "Signed runtime: no local rewriting allowed");
var image = module.GetType("System.Windows.Controls.Image");
Require(image != null && image.IsSealed && image.BaseType.FullName == "System.Windows.FrameworkElement", "Unexpected Image type");
const string hook = "INTERNAL_OnDetachedFromVisualTree";
Require(!image.Methods.Any(x => x.Name == hook), "Runtime already has a detach override; re-evaluate upstream");
var field = image.Fields.Single(x => x.Name == "_imageDiv");
var dom = module.GetType("CSHTML5.Internal.INTERNAL_HtmlDomManager");
var remove = dom.Methods.Single(x => x.Name == "RemoveFromGlobalStore" && x.IsStatic && x.Parameters.Count == 1);
Require(remove.Parameters[0].ParameterType.FullName == field.FieldType.FullName, "DOM reference contract mismatch");
var create = image.Methods.Single(x => x.Name == "CreateDomElement");
Require(create.Body.Instructions.Any(x => x.Operand is MethodReference m && m.Name == "CreateImageDomElementAndAppendIt")
    && create.Body.Instructions.Any(x => x.OpCode == OpCodes.Stfld && x.Operand is FieldReference f && f.FullName == field.FullName), "Image creation contract mismatch");
var shape = module.GetType("System.Windows.Shapes.Shape").Methods.Single(x => x.Name == hook);
Require(shape.Body.Instructions.Any(x => x.Operand is MethodReference m && m.FullName == remove.FullName), "Shape reference cleanup contract mismatch");
var parent = module.GetType(image.BaseType.FullName);
MethodDefinition baseHook = null;
while (parent != null && baseHook == null)
{
    baseHook = parent.Methods.SingleOrDefault(x => x.Name == hook && x.Parameters.Count == 0);
    if (baseHook == null) parent = parent.BaseType == null ? null : module.GetType(parent.BaseType.FullName);
}
Require(baseHook != null && baseHook.IsVirtual && !baseHook.IsFinal && !baseHook.IsAbstract && baseHook.ReturnType.FullName == "System.Void", "Base detach contract mismatch");
var method = new MethodDefinition(hook, shape.Attributes, module.TypeSystem.Void);
image.Methods.Add(method);
var il = method.Body.GetILProcessor();
il.Emit(OpCodes.Ldarg_0);
il.Emit(OpCodes.Call, baseHook);
il.Emit(OpCodes.Ldarg_0);
il.Emit(OpCodes.Ldfld, field);
il.Emit(OpCodes.Call, remove);
il.Emit(OpCodes.Ret);
string output = path + ".candidate104";
assembly.Write(output);
using (var verified = AssemblyDefinition.ReadAssembly(output))
{
    var instructions = verified.MainModule.GetType(image.FullName).Methods.Single(x => x.Name == hook).Body.Instructions;
    Require(instructions.Count == 6 && instructions[4].Operand is MethodReference target && target.FullName == remove.FullName, "Persisted correction mismatch");
}
Require(hash(output) == "909ec6a477dd563e7fbceb570dea04742a93f082fd2739bdd88a0d9fc1e81b8e", "Unexpected transformed runtime bytes");
File.Move(output, path, true);
Console.WriteLine($"RUNTIME104_IMAGE_DETACH_PATCH input={inputHash} output={hash(path)} base={baseHook.FullName}");
