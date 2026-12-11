# The loader, the blacklist, and the compiler

## Mod layout

Mod = folder with `Mod.xml`. Manifest declares metadata + each component:
`Assemblies`, `Blocks`, `Entities`, `Triggers`, `Events`, `Keys`, `Resources`.
Hand-installed mods live `Besiege_Data/Mods/`; Workshop subs
`steamapps/workshop/content/346010/`.

`<ID>` = GUID **game writes on first load**. Never hand-edit, never change after
publish — saved machines refer to blocks by it. Fresh clone has no ID until game
saw it once. Check that before blaming anything else for block not appearing.

### Five elements required, `MultiplayerCompatible` is the missed one

Manifest missing required element = refused whole, mod absent from list:

```
[Mods] ModInfo (at line 1, column 2 in Mod.xml) must contain MultiplayerCompatible element!
[Mods] There was an error loading the mod manifest: .../Mod.xml
[Mods] Not loading MyMod
```

Same rule as *Module attributes: required unless defaulted* below —
`InternalModding.Common.Serialization.Validate` applied to
`InternalModding.Mods.ModInfo`. Required set = every `[XmlElement]` property with
no `[DefaultValue]`:

```
REQUIRED   Name  Author  Version  Description  MultiplayerCompatible
optional   Debug  Icon  WorkshopThumbnail  LoadOrder  LoadInTitleScreen
           Resources  ID
```

**`MultiplayerCompatible` required, nothing suggests it.** Reads like something
single-player mod could omit. Hand-written manifests miss it.

**`Assemblies` not required at all.** Blocks-only mod needs none — so mod whose
entire content *is* assembly can omit it, load with no complaint, do nothing. If
mod is code, check yourself; loader won't.

Don't infer list from other mods. Every mod in wild carries `<Debug>`, looks
mandatory, isn't. Read attributes instead — ~20 lines Cecil over `ModInfo`
properties, find `XmlElementAttribute` with no `DefaultValueAttribute`. Note 06
technique applied to attributes not signatures. Difference between correct build
check and superstitious one.

Console commands: `show_logs true` routes log into in-game console.
`createmod` / `createblock` / `createentity` scaffold XML. `addmodsdir` adds
another mod search dir — how working copy outside `Besiege_Data/Mods/` loads
without copying in.

## Installing during development: symlink the mod folder

Besiege loads mods from `Besiege_Data/Mods/`, one folder per mod, **once at
startup** — every change needs restart, but no reinstall if entry is symlink:

```sh
ln -s /path/to/repo/MyMod "$BESIEGE/Besiege_Data/Mods/MyMod"
```

Link target = whatever folder holds `Mod.xml`. Both layouts work: repo root, or
subfolder beside sources and tools. Subfolder tidier — only mod ships, `.cs`,
`tools/`, `docs/` beside it obviously not part of it. Besiege reads only what
`Mod.xml` names, so sources inside mod folder ignored either way.

Build into install script:

- **`<ID>` generated into `Mod.xml` on first load.** With symlink that write
  lands in working copy — what you want, ID must stay stable for mod's life, so
  commit it. With copy, game writes into copy and repo never gets it.
- **Validate manifest before installing.** Malformed `Mod.xml` = no error in
  game: mod never appears, indistinguishable from not installed. Parse it, check
  every path named by `<Assembly>`, `<Block>`, `<Texture>`, `<Mesh>` exists.
  (Easy way to get there: `--` inside XML comment, which XML forbids.)
- **Build before copy.** Mod shipping prebuilt `<Assembly>` rather than
  `<ScriptAssembly>` needs a built DLL in checkout or it won't load — commit the
  DLL, and have `--copy` snapshot the folder only after a build.

## Where a mod may write

`Modding.ModIO` = sanctioned file API, and only one available: `System.IO.File`
and `Directory` blacklisted (below). Every method takes trailing `bool data`:

```csharp
Modding.ModIO.WriteAllText("config/settings.txt", text, true);   // data folder
Modding.ModIO.ReadAllText("Tips/builder.txt", false);            // the mod folder
```

- `data: false` → mod's own folder. Read-only in spirit, literally so for
  Workshop sub, which Steam overwrites.
- `data: true` → `Besiege_Data/Mods/Data/<ModName><_ID>/`, `ModName` = manifest
  name with spaces stripped, `ID` = manifest GUID:
  `Mods/Data/Clippy_e781508b-39fe-4a34-a98a-c2a2ab265775/`. Place for settings +
  anything mod writes. Survives updates, per-mod, so no namespacing inside it.
  **Survives updates, not a rename:** folder keyed off `<Name>` as well as GUID, so
  changing the mod's display name starts empty folder and strands every file in
  old one. Rename before first release, or carry files across yourself.

`ModIO` finds mod by walking back to **calling assembly** and matching against
manifest — `AssemblyLoader.GetModByAssembly` — else throws
`InvalidOperationException("ModIO called from an assembly not listed in the mod
manifest.")`. Helper DLL not declared in `Mod.xml` cannot do own file access;
hand work to a type in a declared assembly.

### ...and only inside its own folders. Two traps in one method

Both roots go through `ModPaths.GetFilePath(baseDir, path)`, which does more than
combine. **Read it before assuming what a mod can open** — this note said the
opposite for a while, on strength of its first half.

```csharp
Path.Combine(baseDir, path)          // a rooted `path` wins outright...
// ...then, if the result does not end in a separator, its *directory* is taken:
new FileInfo(result).Directory
// ...and that directory is walked upwards looking for baseDir:
throw new Exception("Path is not in mod directory! (" + path + ")");
```

**Mod may only reach own folders.** `Path.Combine` does hand absolute path
straight through — makes it look like it works — but final walk refuses it. So a
player-picked MIDI file, or Besiege's `SavedMachines`, is not something `ModIO`
opens. No other file API: `System.IO.File` blacklisted, `StreamWriter` not among
carve-outs, `XmlSaver.Save` forbidden by name. Mod can read what's under its own
folder or its `Mods/Data/<mod>_<guid>/` — so mod wanting a player file asks them
to put it there.

**Folder argument must end in slash.** Without one, resolved path treated as
*file* and folder acted on is its **parent**, which then usually fails
containment walk too:

```csharp
Modding.ModIO.GetFiles("Songs/", true);   // lists Songs
Modding.ModIO.GetFiles("Songs", true);    // lists the data folder above it
Modding.ModIO.GetFiles("", false);        // tries to list Mods/ -- and throws
```

Last one = natural way to ask "what is in my mod's folder", and the one that
cannot work. Music used it to find block XMLs; catalogue came back empty, and
in game read as *instrument blocks could not be read*. Manifest already lists
every block — read list from there.

**Whatever passes through can land on disk.** `CreateDirectory` makes a folder of
any name at all, so a name from a text box wants checking first — one of these
collected a run of fullwidth digits from somewhere and made a folder of them
every time a panel opened, six before anybody noticed. Check name is plain, and
only ever create the one folder your mod owns; a player-named folder that isn't
there is a mistake to report, not a folder to make.

`ModIO.GetFiles` and `GetDirectories` return **relative** names (mapped back
through `MakeRelativePath`). `ModIO.OpenFolderInFileBrowser` = `Process.Start` on
the folder — not every Linux desktop answers.

### The system's own file dialog ships with the game

`SFB.StandaloneFileBrowser` — the well-known Standalone File Browser plugin — is
in `Assembly-CSharp`, with `Besiege_Data/Plugins/libStandaloneFileBrowser.so`
(GTK3) beside it on Linux. `SFB` namespace not blacklisted:

```csharp
string[] hit = SFB.StandaloneFileBrowser.OpenFilePanel("Choose a MIDI", "", "mid", false);
```

Also `OpenFilePanelAsync`, `OpenFolderPanel`, `SaveFilePanel`, and an
`ExtensionFilter` overload of each.

**Besiege itself never calls any of it** — caller search finds nothing outside
`SFB` — so shipped and unproven: modal GTK dialog over exclusive-fullscreen
Unity 5 window is exactly the sort of thing that hangs. Treat failure as
ordinary, and have a fallback needing no dialog (folder under
`Mods/Data/<mod>/` player drops files into, opened with
`OpenFolderInFileBrowser`).

Note what dialog is *for*: it shows player whole disk, and `ModIO` opens none of
it but mod's own folders. Either check what came back and say so, or don't offer
the dialog.

## Asking whether another mod is installed

`Modding.Mods` — three static methods, public, **not** blacklisted:

```csharp
bool    Modding.Mods.IsModLoaded(Guid id);
Version Modding.Mods.GetVersion(Guid id);   // null when absent
        Modding.Mods.OnModLoaded += handler;
```

Both are thin wrappers over `InternalModding.Loading.ModIds.GetModById`, which is
blacklisted — so this is the *only* way a mod can ask, and it is enough. The guid
is the other mod's `<ID>` from its `Mod.xml`.

Worth pairing with the prefab lookup when the point is to *write* that mod's
block: a mod can be loaded while one of its blocks failed to register, and the
block id comes from the prefab table either way. A registered modded prefab is
named `<mod guid>-<local id>` (see [02](02-blocks.md)), which names another mod's
block exactly as well as it names your own:

```csharp
foreach (KeyValuePair<int, BlockPrefab> pair in PrefabMaster.BlockPrefabs)
    if (pair.Value != null && pair.Value.name == theirGuid + "-" + theirLocalId)
        return (int)pair.Value.Type;
```

**Use `GetVersion` for a `requiredMods` entry rather than a version of your own.**
The entry is `<guid>~L~<version>~<name>`, and `ModList.Compare` finds the match by
guid and then compares the version *strings* — a number hardcoded in your mod is a
machine that warns about a mismatch the player does not have, every time the other
mod updates. (Besiege writes `requiredMods` itself in
`InternalModding.Mods.CompatibilityChecker.OnMachineSave`; you only write it when
you are writing the `.bsg` yourself.) There is no accessor for the other mod's
*name*, so that one is hardcoded — harmless, since names do not change and the
match is on the guid.

## `<LoadInTitleScreen />` decides when the mod's code first runs

Without it: mod loads on level entry. With it: mod loads during startup — only
way to be present on title screen before player entered anything.

Cost, not reversible from inside game: with the flag, Besiege runs mod code
*before* player can reach mods menu, so fatal error locks them out of the game,
not just the mod. Mods never unload once loaded, so mod without flag is still
present on main menu after first level — for anything not specifically about the
title screen, same result at none of the risk.

When a mod has to be there from the start (a VR mod showing the title screen and its
settings), make the lockout impossible rather than unlikely: `OnLoad` in one try/catch that
logs and leaves the game untouched, and the per-frame `Update` the same, switching the
feature off on the first exception instead of throwing every frame. A mod with no blocks
then carries none of the costs below.

### A second cost: your blocks can turn into another mod's blocks

**Symptom.** A block of yours, placed in the editor, shows another mod's mapper — its
sliders, its keys — and runs that mod's behaviour. Loading a mod that sorts earlier in GUID order is what
starts it; yours becomes one of that mod's blocks. Seen
with a sprayer block that became SpecialEffects' spotlight, and with another that
became a piano from the Music mod. Looks like two mods fighting over a module name or an
id. Neither is what it is.

**Cause, read from the game's IL.**

- `InternalModding.Loading.ModIds.AssignIds` numbers every loaded mod's blocks from
  `ModManager.BlockIdStart`, sorted by **mod GUID, then local id**
  (`<AssignIds>m__DB` is `Guid.CompareTo`). A block's effective id therefore depends on
  which other mods are loaded — inserting a mod with a smaller GUID pushes every larger
  GUID's blocks up.
- `BlockPrefabCreator.SetupBehaviour` copies that id into `BlockPrefab.ID` **once**, when
  the prefab is built. `AssignIds` later re-numbers `ModdedBlock.Id` but, for blocks,
  does not touch the prefab. (For entities it does: it rewrites `LevelPrefab.ID`. So the
  gap is specific to blocks.)
- Placing a block runs `ModBlockBehaviourHandler.Awake`, which does
  `moddedBlock = ModIds.GetBlockByEffectiveId(Prefab.ID)` and builds the block's
  modules and behaviours from **that** `ModdedBlock`. A stale `Prefab.ID` names whoever
  now holds the slot.

**How the flag triggers it.** With `<LoadInTitleScreen />` the prefab is built during
startup, numbered against the title-screen mods only. Mods without the flag join later,
`AssignIds` runs again, and any that sort before you shift your real id while your
prefab keeps the old one. Mods loaded in the same early batch are numbered together and
cause nothing. So the mods that hit you are exactly: GUID smaller than yours, no
`LoadInTitleScreen`. Checked against the installed set: SpecialEffects (`876e…`) and
Music (`aca7…`) both sort before a mod with GUID `e847…` and neither has the flag.

**Fix.** Drop `<LoadInTitleScreen />` unless the mod is really about the title screen,
so it is numbered with everyone else. Confirmed in game: the sprayer kept its own
mapper once the flag was removed.

**If you need the flag anyway,** this is untested: nothing stops a mod re-deriving the
id itself, since the prefab object is named `<mod guid>-<local id>` (see
[02-blocks.md](02-blocks.md), "Finding your own block's id at runtime") and
`ModIds.GetEffectiveBlockId(modGuid, localId)` returns the current id — but whether
rewriting `BlockPrefab.ID` after the fact is safe for the rest of the loader was not
checked.

**How it was found, for the next one.** Not from the symptom and not from reasoning
about module names: `CustomModules.DeserializeBlockModules` resolves the element
correctly, which ruled out the module table. The fault only showed once
`ModBlockBehaviourHandler.Awake` was read to see *where* a placed block gets its module
list from. Disassemble with the Mono.Cecil route in
[06-reading-the-game.md](06-reading-the-game.md).

## The blacklist is a namespace prefix test, with carve-outs

`InternalModding.Assemblies.AssemblyScanner` refuses assembly referencing any of
these prefixes, tested as `(namespace + "." + typeName).StartsWith(prefix)`:

```
System.IO            System.Net           System.Xml          System.Reflection
System.Runtime.InteropServices           System.Diagnostics   System.Security
Mono.CSharp          Mono.Cecil           System.CodeDom.Compiler
CSharpCompiler       IKVM                 Microsoft           Mono.CompilerServices
UnityEngine.WWW      UnityEngine.MasterServer                 PlayFab
Steamworks           GameGrind            InternalModding     BesiegeDlc
ModIO
System.Environment   System.Runtime.Serialization             (since v1.91, 2026-12)
System.Configuration System.Management                        (since v1.91)
```

and these **exact type names are exempted**:

```
System.IO.Stream        System.IO.TextWriter    System.IO.TextReader
System.IO.BinaryWriter  System.IO.BinaryReader  System.IO.MemoryStream
System.IO.Path          System.IO.SeekOrigin    System.Diagnostics.Stopwatch
System.Security.Cryptography                    Mono.CSharp.Tuple`2 / `3
```

plus methods forbidden by name, tested as exact `namespace.Type.Method`:
`XmlSaver.Save`, `LevelXMLSaver.Create`, `UnityEngine.AssetBundle.LoadFromFile` and
`LoadFromFileAsync`, `System.Type.Assembly`, `.Module`, `.GetConstructors`,
`.GetConstructor`, `.MakeGenericType`, `.MakeArrayType`, `.GetType`, `.MakeByRefType`,
`.InvokeMember`; since v1.91 also `UnityEngine.Application.CaptureScreenshot`,
`System.Environment.Exit` and `FailFast`, `System.AppDomain.CreateDomain`, `ExecuteAssembly`
and `Load`, `System.Activator.CreateInstance` and `CreateInstanceFrom`. The list also holds
`Application.OpenURL`, `Application.Quit` and `Application.RequestUserAuthorization` without
their namespace, so they never match: a mod may call them.

**v1.91 (December 2026) closed `System.Environment`** except two parameterless getters,
`Environment.NewLine` and `Environment.ProcessorCount` (`WhitelistedMethods`). Anything else on
it refuses the assembly: `GetEnvironmentVariable`, `TickCount`, `GetFolderPath`,
`CommandLine`, `StackTrace`. A mod that read a setting or key from the environment no longer
loads; read it from the mod's data folder instead. `[Serializable]` is
`System.SerializableAttribute`, outside `System.Runtime.Serialization`, and attributes are not
scanned anyway. Every mod should be put through a check that copies these lists after each
game update: the lists change with the game, and a stale copy passes what the loader refuses.

Read carefully — shape is not what people assume:

- **`File` and `Directory` refused, `Stream` and `Path` not.** Mod can handle
  bytes handed to it, cannot go find any. `StringReader` and `StringWriter` are
  `System.IO`, refused despite being pure string work.
- `System.Security.Cryptography` exempted **as a type name**, so individual
  cipher classes under it still refused.
- `UnityEngine.WWW` catches `WWWForm` too by prefix, leaves
  `UnityEngine.Networking.UnityWebRequest` alone.
- **`Type.Name` is a `System.Reflection` call.** `x.GetType().Name` compiles to
  `System.Reflection.MemberInfo::get_Name`; one reference in one method rejects
  whole assembly. Easiest way to trip blacklist without thinking about
  reflection: turns up in logging, in switches over an object's kind, in anything
  formatting a diagnostic. Test with `is` — compiles to `isinst`, costs nothing.

Scanner walks field types, locals, IL operands. Does **not** enumerate custom
attributes — why `[XmlRoot]`, `[XmlAttribute]` etc. are the supported way to name
what a module deserialises even though `System.Xml` is blacklisted as code.

### P/Invoke refused separately, closing the native-code door

`AssemblyScanner` carries a **dedicated P/Invoke check** as well as the namespace
test, own message:

```
"You are not allowed to use PInvoke!"
```

So `[DllImport]` refused on own terms, not merely as side effect of
`System.Runtime.InteropServices` being on prefix list. Read it out of scanner's
string literals:

```sh
./tools/peek.sh dump InternalModding.Assemblies.AssemblyScanner | grep ldstr
```

With `System.Diagnostics` blacklisted too — no `Process.Start` — **a mod cannot
reach native code at all**, by any route. No partial way in, no flag relaxing it.

Worth knowing early: many mod ideas have "wrap the library that already does
this" as obvious implementation. TTS mod cannot load DECtalk, eSpeak, Festival or
SAPI; anything that shape must be reimplemented in managed code or reached over
network — and `UnityEngine.Networking.UnityWebRequest` is the one network API
blacklist leaves alone, at cost of every player running a server.

**And it cannot reach most of the internet.** Unity 5.4's `UnityWebRequest` fails the TLS
handshake with GitHub ("Unable to complete SSL connection"): its TLS is too old for today's
servers. Plain HTTP to your own machine works; an HTTPS API does not. Besiege VR, outside the
loader, fetches through the system's libcurl from its native plugin instead, and two things
there cost something: the game binary exports `Curl_*` symbols of its own, so `dlopen` libcurl
with `RTLD_DEEPBIND` or its internals bind to the game's; and the game's Mono has neither
`MonoPosixHelper` nor zlib, so a download to unpack must be an uncompressed tar.

**The mod cannot start that server either** — `Process.Start` is in `System.Diagnostics`.
Turn it round: the companion starts the game. Steam's per-game launch option
`/path/to/companion %command%` runs it with the game's command line; it forks the game,
works beside it, and exits with the game's code, so Steam's "running" state and Stop
button still follow the game (forward `SIGTERM`). Steam's legacy runtime stub runs such a
prefix on the host, not in a container, so host libraries load. The player sets it once
by hand; a mod cannot. Besiege VR's helper does this (`helper/src/launch.*`); not yet
watched through Steam end to end.

Build-time check wants `MethodDefinition.IsPInvokeImpl` alongside namespace walk,
else it passes an assembly the loader refuses.

Build a check into the build script: scan produced assembly against that list
before game refuses it. Failure arrives with a line number instead of as a mod
that silently doesn't load.

## The compiler is Besiege's own, and it is ancient

Mod ships compiled DLL or C# sources compiled at load (`ScriptAssembly`). Either
way build against Besiege's own `mcs.dll` driven through `libmono.so` — then
build fails where game would.

It is **C# 4**, and old:

- no interpolated strings, no `?.`, no `nameof`, no expression-bodied members;
- **any `enum` declaration segfaults it** — use `int` constants;
- Besiege declares types in **global namespace** colliding with Unity's, and C#
  checks global namespace before `using` directives. Enumerated against
  `UnityEngine`, `UnityEngine.UI`, `UnityEngine.EventSystems`, four matter:
  **`Slider`, `Scrollbar`, `LOD`, `Particle`**. Spell those out in full. `Text`,
  `Image`, `Button`, `Canvas`, `Toggle`, `Dropdown`, `InputField`, `ScrollRect`
  safe unqualified; `EventSystems` collides with nothing. (Fifth name,
  `UnityLogWriter`, collides too, named only so enumeration isn't silently short
  — nobody writes it. Sixth, `Keys`, collides with nothing of Unity's and plenty
  of yours — see next section.)
  Symptom = baffling error against `Assembly-CSharp.dll` — "Type `Slider' does
  not contain a definition for `value'";
- never name a member same as its own type; compiler resolves the member then
  fails to find the type;
- **`foreach` over `Dictionary<K,V>.Values` is an internal compiler error** —
  `CS0584: Unexpected error when loading type
  System.Collections.Generic.Dictionary<TKey,TValue>.ValueCollection.Enumerator`.
  Reads like a broken reference, isn't. Keep a `List<V>` beside the dictionary and
  walk that. (`foreach` over a `List<T>`, `HashSet<T>` lookups and
  `TryGetValue` all fine.)

Second instance of same shadowing hazard, easier to hit and harder to read:
Besiege bundles the **mod.io SDK**, occupying a global `ModIO` namespace
(`ModIO.APIMessage`, `ModIO.UI.*`), while modding API's file class is
`Modding.ModIO`. Inside a file with `using Modding;`, bare `ModIO` is ambiguous,
and the error names two things that look identical. Fully qualify every `Modding`
type — `Modding.ModIO`, `Modding.ModTexture` — rather than relying on the
`using`.

## A short public type name of your own collides three ways

Previous section is about Unity's names shadowed by Besiege's. Same hazard runs
the other way: a short, obvious name for a **public** type of yours is a hazard
against three sets at once — Besiege's globals, `System`, `UnityEngine`.

Trap is that it **compiles**. Inside your own namespace nearer name wins and
nothing complains. Breaks only where something in the *global* namespace does
`using YourMod;` and names the type — a build-time check, a probe compile, a
`ScriptAssembly` file that forgot its namespace.

Two that cost real time on Timer Plus:

- **`Keys`** — global type in `Assembly-CSharp`, table of key-name strings
  (`Keys.Alpha0`, static `String` per key). Mod class called `Keys` fails as
  ``'Keys' does not contain a definition for `Spell'`` with **Besiege's own
  assembly** named as the location, reading like a Besiege API that moved.
- **`Convert`** — not a Besiege global at all; `System.Convert`. Class turning
  Timer Plus's table into real timer blocks was called that. Error:

  ```
  error CS0117: `System.Convert' does not contain a definition for `Spell'
  mscorlib.dll (Location of the symbol related to previous error)
  ```

Both errors name **somebody else's assembly** as location, which is what makes
them read as API drift rather than a name clash.

Two checks, seconds each, worth running on anything shipped `public`:

```sh
./tools/peek.sh types Convert    # substring match; a global has no dot in its name
```

and a probe compile of one throwaway file in the *global* namespace doing
`using System; using UnityEngine; using YourMod;` and naming the type.

## Compiled DLL or ScriptAssembly: the difference that matters

`<Assemblies><Assembly path="X.dll" /></Assemblies>` ships built assembly.
`<ScriptAssembly>` points at folder of `.cs`, game compiles it. Second is far
more convenient; two properties decide the question.

**A ScriptAssembly cannot reference another mod.**
`AssemblyCompiler.ResolveScriptAssembly` builds reference list as

```csharp
AppDomain.CurrentDomain.GetAssemblies()
         .Where(a => !string.IsNullOrEmpty(a.Location))
         .Select(a => a.Location)
```

— everything already loaded into AppDomain. Catch is *when* it runs.
`AssemblyLoader.LoadMod` resolves (thus compiles) every mod's assemblies in
**load** phase; actual `Assembly.LoadFrom` happens in `LoadAssembly`, called from
`ActivateMod`, in **activate** phase. So when a ScriptAssembly compiles, no other
mod's assembly is in AppDomain and its types cannot resolve. Depending on UI
Factory — or any other mod — means shipping pre-built DLL, whose references bind
lazily on first use, by which point other mod is loaded. Every UI Factory
dependent on Workshop ships a `.dll` for this reason.

Symptom if you try anyway: `The type or namespace name 'UI' does not exist in the
namespace 'Besiege'` — reads like missing reference rather than timing problem.

**Compile cached once, never invalidated.** Result goes to
`Besiege_Data/Mods/.CompiledAssemblies/<mod>_<name>.dll`, and resolver's only
test is `File.Exists` on that path — no timestamp comparison against sources
anywhere in the method. ScriptAssembly compiles **once, ever**: edit sources and
game keeps running first build, silently. Delete `.CompiledAssemblies` between
runs, or accept iteration is not what the mode offers.

Either way build against Besiege's own compiler (above) — the one whose opinion
counts.

## Module attributes: required unless defaulted

For block module (`BlockModule` + `BlockModuleBehaviour<T>`),
`Serialization.Validate` builds check list as
`members.Where(m => !m.IsDefined(typeof(DefaultValueAttribute)))` and reports any
the XML didn't supply as *"... must have &lt;name&gt; attribute!"* — after which
**whole block XML is dropped and block never reaches toolbar**.

So: field with `[DefaultValue]` optional, field without one mandatory in every
element of that kind. Besiege's own modules mark optional attributes same way —
`Modding.Modules.Official.ShootingModule` marks eight. Cheap to get wrong,
expensive to diagnose (symptom = missing block, not error), so worth a build-time
check reading module source + block XMLs and holding them to each other.

**C# field initialiser does not make an attribute optional.** `public float Decay
= 2f;` still fails without the marker: initialiser is what the value *becomes*,
`[DefaultValue(2f)]` is what makes the attribute optional. Want both. Writing
initialisers and assuming they sufficed cost a mod nine blocks that wouldn't
load.

**`Validate` returns at first failure**, so log names one attribute in one file
even when a dozen are wrong. Fix from source, not one launch at a time.

**A `UnityEngine.Vector3` field on a module deserialises wrongly, and only
warns.** Before checking anything else, `Validate` walks members for that exact
type and logs

> `<Type>.<field>: UnityEngine.Vector3 does not deserialize correctly. Consider
> using Modding.Serialization.Vector3 instead.`

then carries on and loads the block. Block appears, works, quietly has wrong
numbers — the one failure in this area that isn't a missing block. Use
`Modding.Serialization.Vector3` in anything a module deserialises.

Knock-on: `using Modding.Serialization;` puts a second `Vector3` in scope, so a
file importing it *and* using Unity's `Vector3` no longer compiles. Keep module
classes in own file, import `Modding.Serialization` only there, let behaviour
files use Unity's.

## `modid` on a module element is optional

Widely got wrong, including an earlier version of this note.
`CustomModules.DeserializeBlockModules` reads element's `modid` attribute and
branches on whether it is there at all:

```csharp
// no modid: resolve against the mod that owns this block XML
registeredModules[elementName].FirstOrDefault(g => g.Mod == containingMod)

// modid present: resolve by mod GUID, and nothing else is consulted
registeredModules[elementName].FirstOrDefault(g => g.Mod.Info.Id.ToString() == modId)
```

So **omitting it is correct and normal** — loader already knows which mod the
file came from. It exists so a block XML can use a module a *different* mod
registered. `createblock` writes one — why most block XML in the wild has one and
why it looks compulsory.

Asymmetry is the trap: absent `modid` fine, **wrong** one fatal and silent,
because GUID lookup is then the only thing tried. `Mod.xml`'s `<ID>` is generated
by game on first load, so a value copied from another mod, or hand-written before
that first load, finds no module group at all. Check it at build time only where
present.

## When a block does not appear

Rough order of likelihood:

1. block XML didn't parse — XML comment may not contain two hyphens in a row,
   which prose written with a dash produces easily;
2. required element missing: `ID`, `Name`, `Mesh`, `Texture`, `Colliders`,
   `BasePoint`, `AddingPoints`. `BasePoint` is the one that bites;
3. module attribute missing per rule above;
4. block's `modid`, *if it has one*, doesn't match `Mod.xml`'s `<ID>` — absent
   `modid` is legal, see above;
5. assembly refused by blacklist.

None say anything useful in toolbar. All say something in `Player.log`, tag
`[Mods]`:

```sh
grep -a 'Mods\]' ~/.config/unity3d/Spiderling\ Games/Besiege/Player.log
```

**Search that tag, not your mod's name.** Loader messages name the *file* and the
*element* — `InstrumentType (at line 16, column 6 in Piano.xml) must have loops
attribute!` — never the mod, so grepping your mod name returns nothing and reads
exactly like a mod never loaded. That mistake cost one session an entire wrong
diagnosis: log had all nine errors in it the whole time. `-a` matters too — log
picks up bytes making grep treat it as binary.

## `ModIO` is the mod.io SDK, not Besiege's file helper

Besiege ships the mod.io Unity SDK, whose root namespace is `ModIO`. So a bare
`ModIO.WriteAllText(...)` does not compile: the name resolves to that namespace
and the compiler reports "The type or namespace name `WriteAllText' does not
exist in the namespace `ModIO'". Write `Modding.ModIO.WriteAllText(...)`.

Same shape as `Scrollbar`, which is one of Besiege's own type names and shadows
`UnityEngine.UI.Scrollbar`. When a familiar name will not resolve, suspect a
collision with something the game or one of its bundled SDKs already defines
before suspecting a missing reference.

## A game update switches every mod off

When Besiege's version changes, the loader disables every installed mod on next
start, one pair of lines each in `Player.log`:

```
[ModLoader] Game version changed detected, turning off Besiege VR
[Mods] [Mod Maintenance] Detected a version change: Besiege VR (0.1.0 -> 0.1.0)
```

The version in brackets is the *mod's* own, unchanged — the trigger is the game's.
Nothing in the mod is wrong and nothing it does runs: the mod loads, but
`OnLoad` never fires and no console command exists. Re-enable it in the Mods menu
(and restart if it needs `<LoadInTitleScreen />`). After a Steam update, check this
first before debugging a mod that "stopped working"; grep `turning off`.

## Going around the mod loader: doorstop and Cecil, not BepInEx

A mod shipped outside the Workshop does not have to live inside the loader's blacklist.
What works and what does not on Besiege 1.91 (Unity 5.4.0f3, Linux), tried December 2026
for Besiege VR (`spikes/native/` there):

- **BepInEx 5.4.23.6 does not start.** Its preloader dies in MonoMod on this Mono 2.0:
  `NativeDetour..ctor` NullReferenceException, and with `ApplyRuntimePatches = false`
  `DetourHelper.GetIdentifiable` the same; `HarmonyBackend = cecil` does not help. It
  writes `preloader_<date>.log` in the game folder and nothing else; no
  `BepInEx/LogOutput.log` appears, which looks like "not loaded at all". **No runtime
  detours, so no Harmony**, on this game.
- **UnityDoorstop itself works** (the one in BepInEx's Linux zip, 4.x): `LD_PRELOAD` via
  its `run_bepinex.sh` with `target_assembly` pointed at your own DLL, whose
  `Doorstop.Entrypoint.Start()` runs before any game assembly loads.
- **Patch with Cecil and load from memory.** In `Start()`: read `UnityEngine.dll` and
  `Assembly-CSharp.dll` from `Besiege_Data/Managed`, change them, `Write` to a
  `MemoryStream`, `Assembly.Load(bytes)`. Unity 5.4 loads scripts into a child domain
  ("Loading ... into Unity Child Domain" in Player.log) and still uses the patched images
  there. Take references for the patch through Cecil from your own module, not
  `typeof(...)`: reflecting on a type that uses UnityEngine loads the unpatched
  `UnityEngine.dll` from disk first.
- **Boot hook: `Input..cctor`.** `Application` and `MonoBehaviour` have no static
  constructor in 5.4 (BepInEx's default entry point, `Application..cctor`, would never
  run). `Input`'s runs from the first `InputManager.Awake`, on the main thread with a
  scene loading, where creating a kept GameObject and adding your component works.
- **An internal call has no body to patch.** `Application.OpenURL(string)` is
  `InternalCall` (Cecil: `IsInternalCall`, `HasBody` false), so nothing can be inserted
  into it. What works: add a second `InternalCall` method of the same name with one more
  parameter (`OpenURL(string, bool)`, same attributes), give the original a managed body
  (`call YourHook(url)`, then `ldarg.0; ldc.i4.0; call` the new one) and clear its
  `InternalCall` flag. Mono binds an internal call by `Namespace.Class::Method` when no
  signature was registered, and Unity registers none, so the overload reaches the same
  native function, which ignores the extra argument (x86-64: an unused register). Tried for
  Besiege VR's "link opened in your browser" notice: the browser still opens. The game's
  own callers of `OpenURL` (Assembly-CSharp): `OpenURLOnClick(OnlyOnce)`, `ClickableURL`,
  `CanvasURL`, the workshop/mod.io and missing-skins links. Folders and photos open through
  `System.Diagnostics.Process.Start` instead (`FileBrowserController`, `SaveInformationPanel`,
  `ModIO.OpenFolderInFileBrowser`).
- **Native plugins**: a `.so` in `Besiege_Data/Plugins/x86_64/` is found by `DllImport`,
  and Unity calls its `UnityPluginLoad`. Do not call into the `IUnityInterfaces` it is
  given with today's header: `GetInterface` for `IUnityGraphics` segfaulted 5.4.0f3. The
  player renders on its own thread (`threaded=1`); in a `GL.IssuePluginEvent` callback
  `glXGetCurrentContext()` is the game's GLX context and a `RenderTexture`'s
  `GetNativeTexturePtr()` its GL texture name -- **but not for good**: the name changed
  twice while the title screen loaded (1473 → 1607 → 317), with `IsCreated()` true all
  along, and the plugin copying the old name got magenta and black. Ask for it every
  frame and pass changes on.
- The game's own mod loader keeps working beside all this; Workshop mods load as usual.
- **What a mod loses outside the loader, and what stands in.** `ModConsole.RegisterCommand`
  throws for an assembly no manifest lists ("called from an assembly not listed in the mod
  manifest"); underneath it is `ModConsole`'s private static `consoleController`
  (`BesiegeConsoleController`) and `ConsoleController`'s private
  `RegisterCommand(string, CommandHandler, string)`, which reflection reaches once the
  console exists (null at first; retry). `ModKeys` and the key-mapper UI only know keys a
  manifest declares: keep your own key file and read `Input.GetKey*`. `ModIO` gives way to
  plain `System.IO`. Besiege VR's are `VrConsole`, `VrKeys`, `VrSettings`.

- **From Steam it works the same**, inside the `SteamLinuxRuntime_soldier` container
  (doorstop's script, as launch option `.../run_x.sh %command%`, puts itself just before
  the game in Steam's command line). But a native plugin only sees the container's
  libraries plus the host's glibc and graphics stack: anything else it needs (Debian's
  `libopenxr_loader.so.1` wants `libjsoncpp.so.26`) has to sit beside it and be found
  through its `$ORIGIN` runpath. A library's *own* dependencies do not use the plugin's
  runpath; list them in the plugin's dependencies first, so the soname is already loaded.
  Check with `SteamLinuxRuntime_soldier/run -- ldd <plugin.so>`.

## Unity 5.4's allocator crashes past five 4 GB address windows

Unity 5.4.0f3's memory manager files every block it allocates under the **upper 32 bits of
its address**, and has room for five such windows (the table is in the allocator object; the
function is at `0x64a030` in Besiege 1.91's `Besiege.x86_64`). A block in a sixth window logs
`Using memoryadresses from more that 16GB of memory` to Player.log and then carries on with
index -1: SIGSEGV a few instructions later, under whatever `new` asked for it. The amount of
memory does not matter, only how scattered it is. Unity's allocations are glibc `memalign`,
so glibc's placement decides it: large blocks are separate `mmap`s, and each thread that
allocates may get its own arena, both anywhere in the 47-bit space.

A stock game stays inside five. A native plugin that brings its own threads, an OpenXR
runtime client and a GL context (Besiege VR) spread it wider: the title screen ran, opening
the level editor crashed. Fix, in the launch script before the game starts:

```sh
export GLIBC_TUNABLES="${GLIBC_TUNABLES:+$GLIBC_TUNABLES:}glibc.malloc.mmap_max=0:glibc.malloc.arena_max=1"
```

No mmap'd chunks and one arena: every `malloc` comes from the one contiguous `brk` heap,
which sits low (one window). Measured with a level loaded: Unity's blocks all in the heap
(about 1 GB), no warning, no crash. Other libraries' own `mmap`s are not Unity's and do not
count. If this crash appears in a plain mod, look for something allocating from many
threads, or for very large allocations.

## What the game starts inherits the launch script

Everything a launch script exports for the game (`LD_PRELOAD=libdoorstop.so`, the
`DOORSTOP_*` variables, `GLIBC_TUNABLES`, the game folder and an empty entry, the working
directory, at the front of `LD_LIBRARY_PATH`) is also in every process the game starts. That is
more than it looks: SteamVR's OpenXR client, loaded into the game, starts `vrserver`,
`vrmonitor`, `vrcompositor` and `vrwebhelper` itself when it finds no server running (an
instance created while the old server is shutting down is enough), and their output then lands
in the game's stderr. Those SteamVR processes ran with doorstop preloaded and every allocation
from one brk heap, and `vrserver` crashed as it quit (breakpad dump in `/tmp/dumps`; its
`/proc/<pid>/environ` in the dump shows the game's variables, its parent the game's
pressure-vessel). glibc, ld.so and doorstop read these once, at the start of the process, so a
native plugin can take them back out of its environment (`unsetenv`, and rewrite `LD_PRELOAD`
keeping Steam's overlay) as soon as it loads; the game keeps the settings, children no longer
get them. Mono's `Environment.SetEnvironmentVariable` would do the same from C#.
