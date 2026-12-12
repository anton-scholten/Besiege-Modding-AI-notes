# Reading the game: how any of this was found out

Besiege's modding documentation covers the mod manifest and block XML and stops well
short of the parts a mod actually collides with. Everything here came from five
techniques, all cheap, all offline.

## 1. Mono.Cecil against the game's assemblies

`Mono.Cecil.dll` ships in `Besiege_Data/Managed/`. A ~30-line tool listing a type's
members, or dumping a method's IL, answers most questions in a minute:

```csharp
AssemblyDefinition asm = AssemblyDefinition.ReadAssembly(args[0]);
foreach (TypeDefinition t in asm.MainModule.Types)
{
    if (t.Name != args[1]) continue;
    foreach (FieldDefinition f in t.Fields)
        if (f.IsPublic) Console.WriteLine("field  " + f.FieldType.Name + " " + f.Name);
    foreach (PropertyDefinition p in t.Properties)
        Console.WriteLine("prop   " + p.PropertyType.Name + " " + p.Name);
    foreach (MethodDefinition m in t.Methods)
        if (m.IsPublic && !m.IsSpecialName)
            Console.WriteLine("method " + m.ReturnType.Name + " " + m.Name);
}
```

Variants worth having: dump one method's instructions; find every method whose IL
mentions a string or a member (how "who writes this field?" and "who calls this?" get
answered).

`sig` prints a field's constant where it has one (`f.HasConstant`), so an enum
comes out with its values — `./tools/peek.sh sig BlockType` is where the block
ids come from, and it is faster and less wrong than any list of them.

Run it with the game's own mono against `Assembly-CSharp.dll`. This established
`DisplayInMapper`, `VisualController`, `ContainerDetails`, the timer's mapper keys,
the emulation reference counting, the blacklist and the meaning of `upperLeft`.

**That tool is in this repository**, with a runner that builds it with Besiege's own
compiler and runs it on Besiege's own embedded Mono — no toolchain to install:

```sh
./tools/peek.sh sig FileBrowserSlot          # fields, properties, methods
./tools/peek.sh dump ClickBehaviour          # the same, plus every IL body
./tools/peek.sh member conflict              # who declares a member of that name
./tools/peek.sh calls IsPointerOverGameObject
./tools/peek.sh str "control scheme"         # who loads a string containing it
./tools/peek.sh types Selector -- UIFactory  # UI Factory's assemblies too
```

The mode that matters for notes like these is **`check`**: one `Type` or
`Type::Member` per line in a file, prints `ok` or `MISSING` for each.

```sh
printf 'ClickBehaviour::OnMouseOver\nMachine::LoadMachineInfo\n' > claims.txt
./tools/peek.sh check claims.txt
```

Every API named in these notes is in `tools/claims-besiege.txt` and
`tools/claims-uifactory.txt` for exactly that:

```sh
./tools/peek.sh check tools/claims-besiege.txt
./tools/peek.sh check tools/claims-uifactory.txt -- UIFactory
```

Both clean as of the build named at the top of the README. Run them again before
trusting any of this against a newer Besiege — about a minute, and the difference
between notes that age and notes that mislead. When you learn something new, add its
API to the list along with the prose.

**Read the IL, not just the names.** `upperLeft` looks like a window corner from its
name and type; only `Awake` (finds it by tag) and `UpdateBackground` (clamps against
it) say what it is.

**A nested type is spelled with `/` in a claims file**, the way Cecil's `FullName`
gives it: `StatMaster/GodTools::GravityDisabled`, not the `StatMaster.GodTools.…` you
would write in C#. Bare `GodTools::GravityDisabled` resolves too.

## 2. A throwaway compile

If a member exists with the signature you guessed, a file mentioning it compiles.

```csharp
public class Probe : BlockModuleBehaviour<SomeModule>
{
    public void Look(MSlider s)
    {
        s.DisplayInMapper = false;
        BlockVisualController vc = BlockBehaviour.VisualController;
        Debug.Log(vc.renderers.Length.ToString());
    }
}
```

Compile against the same references the mod uses. Costs seconds, distinguishes "this
member exists" from "this member is what I hope it is" — and catches
static-versus-instance mistakes, which the IL dump doesn't make obvious.

## 3. Strings and asset files

`strings -t d resources.assets` lists GameObject names in file order, and a prefab's
children cluster near it. That's where the block mapper's furniture (`TopBar`,
`WideShadow`, `CrossButton`, `CopyButton`, `Visual`) came from before the in-game log
confirmed which was which.

Asset **bundles** (UI Factory's prefabs, for instance) are a `UnityFS` container:
header, block-info table that may be LZ4 or LZMA and may sit at the end of the file,
then data blocks. Getting the strings out is ~80 lines of Python.

Getting the *structure* out is worth the extra hundred, and `tools/unbundle.py` does
it:

```sh
python3 tools/unbundle.py <bundle>                    # every root
python3 tools/unbundle.py <bundle> Window             # one, with its children
python3 tools/unbundle.py <bundle> Window --fields    # ... and every serialised field
```

It prints the hierarchy, components on each object, each `RectTransform`'s anchors,
size, position and pivot, and with `--fields` the serialised value of every field on
every `MonoBehaviour`. That's how the `Window` prefab's layout in
[04-ui-factory.md](04-ui-factory.md) was established, and how "is this prefab's
background a raycast target?" gets answered in seconds instead of by trying it in
game.

Technique underneath is worth knowing on its own: **Unity's serialized files carry
type trees**, a description of every field of every class in the file, so an object
can be decoded generically without knowing the class. Walk the tree and read the
primitives it names, respecting the align-after flag (`meta & 0x4000`) and the 4-byte
alignment after every string and array. That's the whole trick, and it works for any
asset bundle from this era of Unity, not just UI Factory's.

**The game's own files have no type trees.** `level0`, `resources.assets` and the
`sharedassets*.assets` of the player are SerializedFile version 15 written without them,
so the generic reader above refuses them. For a handful of classes, hand-coding the
Unity 5.4 layout is quick, and `tools/prefabs.py` does it for GameObject, Transform and
the four colliders: the object table gives each object's class id, offset and size, and a
`PPtr` is an int file id and a long path id. **The block prefabs are in `level0`.** That
is how a wheel's colliders were read (see 02-blocks.md) where no decompile shows them,
because they are serialised on the prefab, not made in code.

## 4. Taking art and audio out of the game

If a mod wants to look or sound like Besiege, the material is already on the player's
disk, and two things make it cheaper to reuse than to redraw.

**The level editor renders a thumbnail of every entity**, cut out against
transparency, so a picture of the sheep, the peasant and everything else already
exists. A still under an affine transform about the character's feet — squash,
stretch, tilt, spin — is most of the animation such a thing needs.

**Which audio belongs to what is readable, not guessable.** Walk the level-editor
scene's prefab for an entity and read the `AudioClip` references off its components:
the sheep bleats because `SheepV2` really does carry `SheepBleet1..4`. Unity keeps the
audio in one-sample FMOD banks rather than plain samples; the PCM ones unwrap to
`.wav`. Expect to trim to where they're audible and level them to a common loudness —
the game's own mix spans about 21 dB, compensated for elsewhere.

Anything built this way belongs on the player's machine, not in the repository; see
[10-resources-and-publishing.md](10-resources-and-publishing.md).

## 5. Make the mod tell you

The game is the only authority on anything visual or timing-related, and it answers
questions asked in the log. Print what a measurement *found*, once per session, rather
than only what it decided:

```
[MyMod] mapper part 'Background' at (x:2508.60, y:1540.87, width:874.80, height:389.88)
[MyMod] docking to 'Visual' at (x:3195.42, y:1831.61, width:93.31, height:93.31)
```

The second line diagnosed a bug two rounds of reasoning had failed to. Output goes to
`Player.log` — on Linux `~/.config/unity3d/Spiderling Games/Besiege/Player.log` — and
to the in-game console with `show_logs true`.

### Driving the game with nobody at the keyboard

A mod that only loads on level entry (no `<LoadInTitleScreen />`) needs someone to click
into a level before it can be tested at all. On Linux that someone can be a script:

- **XTest through ctypes** — `libXtst.so.6` and `libX11.so.6` are on any desktop, no
  package or header needed — moves the pointer, clicks and types into Besiege, including
  under XWayland on a Wayland desktop. Besiege's collider-based menus answer it like a
  real mouse, and `Ctrl+K` then typed text runs console commands.
- **The window must be focused**, or the keys go to whatever is. Besiege's X11 window has
  **no WM_CLASS** (empty `resourceClass`); match its title, which is exactly `Besiege`. On
  KDE a KWin script over DBus raises it:
  `qdbus6 org.kde.KWin /Scripting loadScript focus.js name`, then
  `qdbus6 org.kde.KWin /Scripting/Script<id> run`, with `workspace.activeWindow = w` for
  the window whose `caption === "Besiege"`.
- **The title screen's menu items drift** — the planets orbit — so a click must be placed
  from a capture taken just before it (`import -window <id>`, find the item by colour) and
  may need a retry. The static labels (`MODS`, top right) are a reliable way to check input
  is arriving at all.
- **Watch `Player.log` for the mod's own "loaded" line** rather than sleeping: level load
  time varies by tens of seconds.
- **Or skip the clicking: `Application.LoadLevel(name)`** from the mod, with a scene name
  taken from `strings Besiege_Data/globalgamemanagers | grep '\.unity'` (`TITLE SCREEN`,
  `BARREN EXPANSE`, `LEVELS/1`..., and **the level editor is `MasterSceneMultiplayer`**).
  The load blocks one frame whole, so the gap between two `Update`s with
  `Time.realtimeSinceStartup` across the scene change is its length. The level editor took
  9.5 s on a fast machine (December 2026), the same with the mod idle and with glibc's
  malloc tunables changed: that time is the game's, not a mod's to win back.
- **The title's buttons load differently from `LoadLevel`.** The level editor's is
  `StartLevelEditor` (a `ClickBehaviour`; call its `LoadLevel()`), the other starts are
  `StartGameButton` (field `levelToLoad`, static `isLoadingLevel`). They load asynchronously
  (`BesiegeEntryPoint.loadingLevel` set around `LoadSceneAsync`): about 1.2 s of fade with no
  flag set, then about 10 s of loading with frames still coming. A mod waiting for "the frame
  stalls" never sees this load; read those flags (and `Application.isLoadingLevel`) instead.
  Press the real button when testing load behaviour; `LoadLevel` takes the other path.

## 6. Build checks, and how they quietly stop checking

Most of what goes wrong in a Besiege mod is invisible at runtime — a block that's
absent, a module that never attached, an assembly the loader refused — so answer those
questions at build time instead. All three are cheap: parse the block XML and assert
the elements Besiege requires; read the module class's `[XmlAttribute]`/
`[DefaultValue]` markers and hold the XML to them; walk the built assembly for
blacklisted namespaces. Each well under a hundred lines, each replaces a launch.

Two ways that machinery rots, both of which happened here:

- **A checker whose own compile is silenced stops being a checker.** These tools are
  themselves C# built by the same ancient compiler, and a build script compiling them
  with `>/dev/null 2>&1` and carrying on will, the day one fails to compile, silently
  run the *previous* build's binary — or skip the check and still print nothing. A
  stale checker reporting "OK" is worse than no checker. Delete the old binary first,
  and fail the build if the checker won't compile.
- **Don't share a scratch directory between mods.** A build script copied from a
  neighbouring repo keeps its `/tmp/besiege-<other-mod>-build` path, and two repos
  then overwrite each other's compiled checkers. Name it after the mod.

When a check fires, make it say what to *do*: "give the field a `[DefaultValue]` to
make it optional" beats "missing attribute".

## Things that bit, or nearly did

- **Headless tests run the managed half of `UnityEngine.dll` only.** A test host that loads Besiege's
  Mono and the game's assemblies without the engine runs `Vector3`, `Mathf`, `Quaternion` multiplication
  and the like, but anything that is an internal call into the engine — `Quaternion.AngleAxis`,
  `Quaternion.Inverse` among them — throws `MissingMethodException` (`INTERNAL_CALL_...`). Keep code
  the tests reach to the managed operators (a rotation about an axis is three lines of Rodrigues), which
  is also faster in game: an internal call costs far more than the arithmetic.
- `mod.besiege.co.uk` serves docs over plain HTTP with a broken TLS handshake on
  HTTPS. Fetch over HTTP.
- Resource loading is **case-sensitive on Linux**, and Workshop mods authored on
  Windows regularly fail on it (`Fire.ogg` declared, `fire.ogg` on disk). If a
  resource "cannot be opened", check the case before anything else.
- `Modding.Configuration` persists settings through `XDataHolder`, whose write method
  (`AddValue`) has an unconfirmed signature. Reachable, undocumented — check the IL
  before depending on it.
  Simpler: a `key=value` text file in the mod's data folder through `Modding.ModIO.ExistsFile`,
  `ReadAllLines` and `WriteAllLines` (each with `data: true`; see
  [01](01-loader-and-blacklist.md), "Where a mod may write"). The Sand mod keeps its panel's settings
  so, written a second after a change and once more from `OnApplicationQuit` — compiled and wired, not
  yet confirmed in game.
- `ModConsole.RegisterCommand(string, CommandHandler, string)` is confirmed:
  `CommandHandler` is a `void(string[])` delegate, and a method group converts to it
  implicitly, so `RegisterCommand("mycmd", OnCommand, "help")` is all it takes. Empty
  help text and a colon in the name both throw, and it resolves the calling assembly
  against the manifest the same way `ModIO` does — so a helper DLL the manifest
  doesn't list cannot register commands.
- A simulation runs on a **clone** of the machine. `OnSimulateStart` and
  `OnSimulateStop` land on the copy, never on the block an editor panel is editing.
  Anything that must be true for both has to be re-checked per frame rather than
  switched from those callbacks.
- **There is no explosion event, but every explosive has the same public fields.** `ExplodeOnCollideBlock`
  and `ControllableBomb` (blocks), `ExplodeOnCollide` and `ExplodeOnCollideSmall` (level objects),
  `SmallExplosion` and `CannonBallExplosion` (cannonballs and small bombs) all carry public `radius`,
  `power`, `upPower` and `hasExploded` (and a private `explosionPos`; `transform.position` is close
  enough on the frame it is noticed). The only event in sight, `CollisionHook.ExplosionHappend`, is per
  object: it tells a thing it has been hit, not that something went off. So poll: a machine's
  `SimulationBlocks` for the two block types (cheap, every few frames), `FindObjectsOfType` for the rest
  (a few times a second), and note each instance ID once. The effect prefab, `ExplosionEffectAdv`, keeps
  its own `maxPower` and `maxRadius` private.
- **`StatMaster.stopZoomCounter` is readable, not writable** (its setter is not public), and
  `StatMaster.DisableCameraZoom(false)` is how a hold is given back. A count above the holds a mod knows
  it has taken, with the pointer over no uGUI object and no button down for a second or two, is a hold
  nobody is going to release (Besiege's own are given back as the pointer leaves its scrollbars); calling
  `DisableCameraZoom(false)` that many times gets the wheel back.
- **Reflection, for a look at the game's types, runs offline** in the same host that runs the tests
  (`Assembly.LoadFrom` on `Assembly-CSharp.dll`, then `GetTypes`/`GetFields`): the field's `IsPublic` says
  whether a mod can name it at all, which a decompiler dump does not make obvious.

## Searching the scene costs milliseconds, and `SingleInstanceFindOnly` searches every call

`Object.FindObjectsOfType<T>()` (and `FindObjectOfType<T>()`) for a **script** type walks every
MonoBehaviour in the scene: measured 3-7 ms in a campaign level and up to 30 ms on a world's islands
(Unity 5.4, Linux). Native types (`Canvas`, `Renderer`, `Camera`) are much cheaper. A search on a
timer, "only twice a second", is a hitch twice a second, which a flat game hides and a headset does
not. Search when something changed (a scene loaded, a window opened), cache what you find, and
re-check the cached objects for null rather than searching again.

`SingleInstanceFindOnly<T>.Instance` (the base of `WinScreen`, `DestructionBar` and others) runs
`FindObjectOfType<T>()` on **every call while no instance exists**: read every frame in a scene
without one (the title, the islands) it cost 5 ms a frame. Look it up yourself, once per scene.

Walking a component's type names (`GetType().ToString()`, the way round the blacklisted
`Type.Name`) allocates a string per call: done for every toolbar button every frame it was most of a
millisecond. Behaviours on an object rarely change, so cache the answer by `GetInstanceID()`.

## Garbage is a hitch: Unity 5.4's collector stops the game 10-15 ms

Besiege's Mono uses the Boehm collector, stop-the-world and not generational. Each run stopped
the game 10-15 ms (measured in a level, Linux), and a mod allocating 0.4 MB a frame set one off
more than once a second: invisible on a monitor at 60 fps, a stutter in a headset. Measure with
`System.GC.CollectionCount(0)` per frame and `GC.GetTotalMemory(false)` before and after a
section. Keep the heap reads out of normal profiling: read at every one of ~60 marks a frame,
the game crashed about one level load in five (a SIGSEGV in Unity's own loop, Besiege VR, 5 in ~22
runs; none in 21 without them). It came back once the heap reads were on again: a SIGSEGV in
`std::_Rb_tree_increment` under the player loop right after the level editor loaded. The cause is
not proven, but ask for them apart (Besiege VR: `BESIEGEVR_PROFILE=alloc` only). What made the garbage, in order of size:

- **`Object.name` allocates a new string on every read** (it is copied out of native memory).
  A walk comparing names, or `name.Contains` in a parent loop, makes a string per node per frame.
  Keep names by `GetInstanceID()` in a dictionary, forgotten every few seconds and on a scene
  change in case something is renamed. `name.ToLower()` doubles it.
- **`Transform.Find`-style recursive walks by name** over a big hierarchy (the block bar holds
  every block): keep the found transform, re-check it is still alive and under the parent
  (`IsChildOf`), and search again only when it is gone, or on a timer when it was never found.
- **`foreach (Transform child in t)`** creates an enumerator object per loop; on recursive walks
  that is one per node. `for (int i = 0; i < t.childCount; i++) t.GetChild(i)` does the same
  without, in the same order (Unity's enumerator indexes the same way).
- **`GetComponentsInChildren<T>()` returns a fresh array**; the overload
  `GetComponentsInChildren<T>(bool includeInactive, List<T> result)` exists in 5.4 and fills a
  list you keep.
- **Log text built before the check that drops it** (`Note(r, "measured " + rect)` when `Note`
  returns early for all but one call in a thousand): pass the parts, format when logging.
- `Material.HasProperty(string)`/`GetColor(string)`: use `Shader.PropertyToID` once and the int
  overloads.

The win screen is `HUD/ZONE COMPLETE` (`WinScreen`, public `Visible`), present and active in every
level with a full-screen backdrop (`BG`) and its parts switched off until a win: a mod that drops
full-screen overlays (as invisible) drops it too.

## An unassigned `Quaternion` is (0,0,0,0), and it fails quietly

A `Quaternion` field that is never assigned is all zeros, not identity. Multiplying a vector
by it gives the vector back, so code using it as a rest rotation looks right while nothing
turns; `Quaternion.Angle` against it reads 180 whatever the rotation. Besiege VR's title
system kept its orbits still while the planet spun because the rest pose was never stored.
A log of `Quaternion.Angle(now, rest)` stuck at 180 is the tell. Initialise rest rotations
where they are declared, `= Quaternion.identity`, or assert them when used.

## Turning a game's physics body: velocity, and mind its centre of mass

A non-kinematic body with interpolation on (the title's `PlanetRotateMouse` planets) mostly
puts back a rotation written to its transform: the next physics step and the interpolation
take it from the body. Set `angularVelocity` instead, as the game's own drag does. The body
turns about its centre of mass, which for a mesh of uneven parts is not where it is drawn
round: Besiege's title planet swung towards the camera and back when tipped. Set
`centerOfMass` (local) to the drawn middle while turning it, and put the old value back when
done, since the game's own spin then turns about the new point too.

## A whole decompile, when signatures are not enough

`ilspycmd -p -o <dir> Besiege_Data/Managed/Assembly-CSharp.dll` writes every type as a `.cs` file
(about 2600) in a minute or two; grep it for the behaviour on a dumped object (the dump's
component list names the type). Installed as a .NET tool without a system-wide runtime it fails
with "libhostfxr.so not found": point `DOTNET_ROOT` at the SDK's folder (`~/.dotnet`).
