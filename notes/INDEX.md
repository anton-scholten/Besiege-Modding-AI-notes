# Section index

Every `##` heading in every note, with line number. Read one section, not whole
note:

```sh
sed -n '186,265p' notes/01-loader-and-blacklist.md    # "The blacklist is a namespace..."
grep -n '^## ' notes/04-ui-factory.md                 # sections of one note
grep -rn 'DisplayInMapper' notes/                     # which notes name a symbol
```

Regenerate after editing a note: `./tools/index.sh`. Symbol map hand-kept, lives at
bottom.

## 00-dangers.md

- `10` The mod will not load, or the build lies
- `32` A block or module does not appear, or appears as something else
- `58` Saves and identity
- `68` Lifecycle and global state
- `92` Input and UI
- `109` Rendering, physics, audio
- `135` Publishing
- `142` Working method

## 01-loader-and-blacklist.md

- `3` Mod layout
- `53` Installing during development: symlink the mod folder
- `80` Where a mod may write
- `178` Asking whether another mod is installed
- `214` `<LoadInTitleScreen />` decides when the mod's code first runs
- `282` The blacklist is a namespace prefix test, with carve-outs
- `396` The compiler is Besiege's own, and it is ancient
- `434` A short public type name of your own collides three ways
- `471` Compiled DLL or ScriptAssembly: the difference that matters
- `508` Module attributes: required unless defaulted
- `547` `modid` on a module element is optional
- `572` When a block does not appear
- `599` `ModIO` is the mod.io SDK, not Besiege's file helper
- `611` A game update switches every mod off
- `627` Going around the mod loader: doorstop and Cecil, not BepInEx
- `694` Unity 5.4's allocator crashes past five 4 GB address windows
- `719` What the game starts inherits the launch script

## 02-blocks.md

- `3` Geometry conventions
- `24` Finding your own block's id at runtime
- `97` The toolbar icon is cached on disk, and nothing invalidates it
- `115` A generated mesh has to be wound right the first time
- `139` A block needs `<AddingPoints>`, and `hasAddingPoint="true"` is not a substitute
- `199` The toolbar icon
- `246` A model's node may already turn it the way you want
- `255` A mesh may be an outer skin with no inside
- `263` Colouring part of a block's mesh, without a second material
- `284` Taking the skin picker off a block
- `343` A block's visual is not its transform
- `354` The limits dial's little block is posed by `<LimitsDisplay>` alone
- `394` How a machine save names a modded block
- `460` Text in the world draws through everything, until you change its shader
- `522` `MSlider` does not clamp, but loading does
- `545` A block that previews itself needs a clock every block shares
- `567` Values that only some settings can use
- `580` A lamp block shadows itself, and `shadowNearPlane` is the way out
- `620` The terrain does not take shadows from a light you add
- `650` Making a block decoration: collider, visibility, mass
- `682` `detectCollisions = false` makes a block nothing can be built on
- `720` Bisect a block fault with an empty block
- `737` A wheel is eight boxes, not a sphere or its mesh

## 03-keys-and-automation.md

- `3` `MKey` carries the whole automation feature
- `12` Reading an emulated key
- `82` Variables are keys with names
- `93` A binding set in code needs `ApplyValue`, or it falls back
- `117` The logic gate block, from the inside
- `407` The timer block
- `429` `MSlider.Value` does not clamp, and `Min`/`Max` are settable
- `445` Hiding a block's controls from Besiege's mapper
- `455` Starting the game from a shell needs Steam's app id
- `463` Pressing Besiege's keys from outside the keyboard
- `476` Holding the mouse button still starts a box selection

## 04-ui-factory.md

- `3` Besiege's own interface cannot be borrowed
- `60` What UI Factory is
- `220` Four more that cost something to find
- `252` Two that stop a panel dead
- `285` Dragging a number in an `Input Field`
- `337` One owner per `SetActive`, or the last writer wins
- `352` Two rows governed by one control
- `359` Rows that come and go, and closing up the gap
- `384` Tooltips
- `430` A window sized to its contents needs an edge to grow from
- `439` Depend on it softly
- `484` If you build a text field by hand
- `509` Committing a setting is not the same as setting it
- `538` Rebuild or rebind, but write every caption every time
- `571` Do not churn `DisplayInMapper`
- `586` The `Window` prefab's Viewport masks nothing until you size it
- `628` Hover swell does not ask whether the control works
- `642` The wheel over your panel also zooms the camera
- `687` `Scrollbar` is one of Besiege's own type names
- `696` The Bridge components, in full
- `714` Any part of a window can be a drag handle
- `733` Keep your canvas below `sortingOrder` 30000
- `740` Own the window's anchors before remembering where it is
- `754` You cannot colour a UI Factory graphic; put one of your own in front of it
- `774` A button inside a button works; a heading that fits its own button is the work
- `788` Whether a prefab's label is the prefab
- `797` Adding a toggle to the settings fold-out's GOD group
- `815` UI Factory has no colour picker, and Besiege's is out of reach
- `845` Borrowing a prefab's own corners
- `857` What is in UI Factory's sprite bundle cannot be listed
- `870` Committing a typed value
- `886` The house style: how a selector and a toggle are built
- `979` Besiege's intersection warning sits at the pointer

## 05-docking-a-window.md

- `3` The problem
- `14` The recipe
- `47` Which renderer is the window
- `85` A docked panel wants no title bar
- `104` Closing with the mapper needs polling, not the close event
- `124` Recolouring a UI Factory Slider's track
- `139` Bringing an `Options` selector's arrows in
- `146` Three things that are not obvious once the geometry is right
- `158` Moving the mapper's own rows: `Top` destroys `Z`
- `200` Make it say what it found
- `207` Related useful pieces

## 06-reading-the-game.md

- `7` 1. Mono.Cecil against the game's assemblies
- `80` 2. A throwaway compile
- `100` 3. Strings and asset files
- `143` 4. Taking art and audio out of the game
- `163` 5. Make the mod tell you
- `214` 6. Build checks, and how they quietly stop checking
- `238` Things that bit, or nearly did
- `287` Searching the scene costs milliseconds, and `SingleInstanceFindOnly` searches every call
- `304` Garbage is a hitch: Unity 5.4's collector stops the game 10-15 ms
- `338` An unassigned `Quaternion` is (0,0,0,0), and it fails quietly
- `347` Turning a game's physics body: velocity, and mind its centre of mass
- `357` A whole decompile, when signatures are not enough

## 07-audio.md

- `7` `OnAudioFilterRead` runs *after* the source's 3D stage
- `67` The source must be playing at all
- `73` The audio thread
- `85` Let the source outlive the gate
- `94` DC is not always a bug
- `102` The master volume slider does not reach a block's AudioSource
- `134` A limiter has to live where the sum is
- `162` Sample rate

## 08-block-lifecycle.md

- `10` A simulation runs on a clone, so the run callbacks go to a different object
- `65` `IsSimulating` is false on a building block, even mid-run
- `84` `BuildingUpdate` runs — but only while nothing is simulating
- `136` The build machine is hidden for the run
- `142` The rule: reconcile, do not react
- `173` Holding the keyboard while a mod types

## 09-overlay-ui.md

- `8` Tab hides the game's interface, and yours is part of it
- `24` Use uGUI, not `OnGUI`
- `54` A canvas over Besiege's UI does not stop it being clicked
- `115` A click goes to the first handler at or above what it hit
- `167` What `StatMaster.inMenu` actually turns off, and what it doesn't
- `252` Two transparent Images that overlap composite darker
- `272` Rich text is lowercase-only, and Besiege's captions are not
- `284` Read the player's real keybindings, do not print the defaults
- `293` A mod key's default may collide with the game's, and nothing will say so
- `313` Scene names tell you where the player is
- `331` Hundreds of lines: one `MaskableGraphic` mesh, not an `Image` each
- `352` Turning an overlay canvas into a camera canvas changes what moves it
- `364` A uGUI object under the pointer switches off Besiege's world hover

## 10-resources-and-publishing.md

- `3` `<Resources>` is a manifest, and that is a design decision
- `45` Uploading resets your Workshop preview image
- `80` A preview over 1 MiB fails every upload as "limit exceeded"
- `108` A read-only file in the staging folder stops every upload
- `126` `<ID>` and what breaks
- `133` What ships and what is fetched
- `150` The words your mod shows: Besiege's localisation cannot hold them
- `208` Translating the words is only half of it: the font has to draw them
- `253` `ModIO` reads and writes UTF-8, so a translation file needs no encoding of its own
- `263` `ModIO`'s second argument: the mod's folder, or its data folder
- `279` The README every mod in this family uses
- `300` Install
- `301` <one section per thing the player does>
- `302` Notes
- `303` Credits
- `304` Licence

## 11-the-load-screen.md

- `7` The file browser is mesh UI, not uGUI
- `52` Repainting a copied slot button: three wrong answers and the right one
- `86` A copied button shows the *original's* tooltip — but you can repoint it
- `112` `IVirtualObject.Date` is a `Double`, and it is not an OLE automation date
- `127` Do not join paths; follow the browser
- `140` Writing in Besiege's font without a `Text` or a `TextMesh`

## 12-machines-and-saves.md

- `6` Besiege autosaves already, and has for years
- `31` Retuning a block does not count as changing the machine
- `66` Reading a `.bsg` when `System.IO.File` is blacklisted
- `84` Writing another mod's block into a machine
- `100` `MachineInfo` and `BlockInfo`
- `132` Some blocks are several blocks
- `179` Loading a machine from a mod
- `192` Adding blocks to the machine, as a selection the player can move
- `236` One undo step for an edit that touches several controls
- `272` Reading another block's settings, and taking it off the machine
- `320` Your own steps in the machine's undo history
- `348` An undo closes the block mapper, and your panel with it
- `391` Writing a `.bsg`: `XmlSaver.Save` is forbidden
- `429` Steering the save and load screens, and changing what they write

## 13-drawing-over-the-machine.md

- `6` Use the game's own placement ghosts
- `33` Anything you build yourself has to be put on the machine's layer
- `43` Where to parent it
- `55` Blocks that are in two places
- `80` `Shader.Find` only finds shaders that shipped in the player's build
- `85` Scale a shell about its own middle

## 14-recovering-lost-source.md

- `9` You already have a decompiler's worth of tooling
- `26` What survives compilation, and what does not
- `37` The original was probably not built by Besiege's compiler
- `56` The check that is worth doing
- `72` Keep the harness for the cleanup afterwards
- `122` Two things this does not prove

## 15-level-state.md

- `7` A block behaviour only reaches its own block
- `44` Level state is global, and nothing puts it back for you
- `100` Derived thresholds go stale
- `117` Do not log per body
- `123` The level's people decide "grounded" by their own layer mask
- `164` The time scale and the progress bar, from outside
- `186` Winning a level from code, and what the win screen is made of

## 16-cloning-a-built-in-block.md

- `11` Read three things, in this order
- `24` The numbers are not guessable, and they are all right there
- `45` What the block XML can and cannot declare
- `67` API drift is silent until you compile
- `79` Match the mapper's shape too, not just the behaviour
- `91` What not to copy

## 17-level-editor-objects.md

- `12` There is exactly one hook, and it fires on the prefab
- `69` The SETTINGS tab takes the same controls a block's mapper does
- `121` Level variables are the way a level drives one object
- `157` A modded event gets a much poorer set of controls
- `168` Entity XML notes
- `189` An entity's `<Mesh><Rotation>` does not turn the way a block's does
- `199` The SETTINGS tab is Besiege's block mapper, so a docked panel serves it too
- `211` From a palette button to the object, and to a block's model
- `229` Checked

## 18-vendoring-unity-code.md

- `7` The compiler will reject code that compiles anywhere else
- `17` A prebuilt asset bundle is per graphics API, and Linux is not Windows
- `52` Upstream's lifetime assumptions are wrong here
- `71` Read the shader before believing a setting does something
- `83` Provenance is not optional
- `94` Checked

## 19-multiplayer.md

- `7` Reading chat: the only hook is a log line
- `53` The chat window is uGUI, and a mod can dock to it
- `96` Finding another player's machine, and its core block
- `125` Players
- `145` `StatMaster` says which side you are on
- `151` Player name labels face the game camera, every LateUpdate

## 20-rendering-and-cameras.md

- `7` Drawing to the window after `WaitForEndOfFrame` does nothing
- `55` A frame cap, or any sleep between frames, makes the next frame slower
- `79` `Camera.Render` on the game's own cameras, then put them back
- `107` The title screen is all orthographic
- `123` Squeezing the game into part of the window
- `137` Finding Besiege's menus on screen
- `228` Steering the game's mouse picking without moving the mouse
- `256` Dragging the move and turn handles with a redirected pick
- `278` The block outline is a second render from `Camera.main`'s view
- `308` A camera rendering to a texture gets no mouse events
- `328` A RenderTexture you copy into dies when the game goes fullscreen
- `344` The player pauses when its window loses focus
- `354` `UnityWebRequest` polling a local process keeps up with the frame rate
- `370` The orbit camera pushes itself in front of your colliders, unless they are named "Floor"
- `381` Middle-click focus is a click, not a press; `F1` resets the camera
- `393` Re-aiming the game's thumbnail camera
- `407` Recolouring a game particle system: start colour, not the material's tint
- `425` The title screen is a 3D scene behind orthographic cameras
- `582` The move, rotate and scale handles size themselves from `Camera.main`
- `599` Moving the toolbars' buttons yourself
- `763` The game's own window dragging
- `779` Where the mouse is read, for a mod outside the loader
- `807` Reading a render back: ARGB32, and no depth shader
- `824` The skin picker, and a block icon's skin
- `841` Checked

## 21-many-particles-and-gpgpu.md

- `9` Besiege's physics runs at 100 Hz, which halves every budget you assumed
- `25` Rigidbodies are the obvious answer and they run out early
- `36` Graphics API census: what 5.4 has, and the five things it does not
- `66` Two GPGPU routes, and Besiege ships a worked example of both
- `226` `BuoyancyManager` is the template for coupling a mod simulation to PhysX
- `275` Threads are allowed, and that is where CPU headroom is
- `345` No native code, so no physics library
- `353` A wheel's dust cloud is reachable
- `375` Emitting into Unity's own particle system, and leaving the game's alone
- `397` A dense spatial grid over every particle's bounds
- `407` Checked

# Symbol map

Which note names a thing. Notes by number; open section index above, then note.

| Symbol / topic | Notes |
| --- | --- |
| `Modding.ModIO`, file access | 01, 02, 06, 10, 12 |
| `AssemblyScanner`, blacklist, P/Invoke | 01 |
| `ScriptAssembly` vs prebuilt DLL | 01 |
| global type names, `Slider`/`Scrollbar`/`Keys`/`Convert` collisions | 01, 04 |
| `[DefaultValue]`, module attributes | 01, 06 |
| `Mod.xml`, `<ID>`, required elements | 01, 10 |
| `<LoadInTitleScreen />`, `ModIds.AssignIds`, `BlockPrefab.ID`, block taking another mod's mapper | 01, 02 |
| `OnEntityPrefabCreation`, entity id scope | 17 |
| `Modding.Mods`, is another mod installed, `requiredMods` | 01 |
| `BlockPrefab`, `PrefabMaster`, block ids | 02, 03, 13 |
| `BlockTypeIconCreator`, toolbar icon cache | 02 |
| `<AddingPoints>`, `<BasePoint>` | 01, 02 |
| `<LimitsDisplay>`, limits dial | 02, 16 |
| `<Icon>`, icon camera, mesh scale | 02 |
| `MKey`, emulation, variables, timer | 03 |
| `MSlider`, clamping, `logScaling` | 02, 03, 04, 06, 16 |
| `MapperType`, `DisplayInMapper` | 02, 03, 04, 05, 12, 16, 17 |
| `BlockMapper`, docking, row layout | 02, 04, 05, 12 |
| `SaveableDataHolder`, `GetMapperType` | 04, 12, 16, 17 |
| UI Factory prefabs, `Besiege.UI.Make` | 04 |
| `ScaleAnimation`, `Translator`, Bridge components | 04 |
| `Chooser` / `Swell` house style | 04 |
| `StatMaster.DisableCameraZoom`, `SetInMenu` | 04, 08 |
| `StatMaster` flags generally | 02, 04, 06, 08, 12, 15, 19 |
| `OnAudioFilterRead`, audio thread, `AudioMixer` | 07 |
| `OnSimulateStart` / `Stop`, sim clone | 03, 06, 08, 17 |
| `BuildingUpdate`, `IsSimulating`, `levelSimulating` | 08 |
| `SimBehaviour`, level-wide components | 15 |
| `Physics.gravity`, global state restore | 08, 15 |
| `Camera.eventMask`, `IsPointerOverGameObject` | 06, 09 |
| own canvas, `sortingOrder`, `OnGUI` | 09 |
| `Camera.Render`, `RenderTexture`, `OnPostRender`, `WaitForEndOfFrame` | 20 |
| camera `rect`, `ScreenSpaceCamera`, title-screen cameras | 20 |
| `Application.runInBackground`, `UnityWebRequest` polling | 01, 20 |
| `foreach` over `Dictionary.Values` compiler error | 01 |
| `<Resources>`, `ModResource`, Workshop upload | 10, 18 |
| `AssetBundle`, shader per graphics API | 01, 12, 18 |
| `FileBrowserSlot`, `SimpleUIButton`, load screen | 06, 11 |
| `IVirtualObject`, `.Date` | 11, 12 |
| `MachineInfo`, `BlockInfo`, `.bsg` format | 02, 06, 12 |
| `XDataHolder`, `XData`, `XmlSaver.Save` | 01, 06, 12 |
| `LoadMachineInfo`, `AddBlocksFromInfo` | 06, 12 |
| `GhostTrigger`, placement ghosts, overlays | 13 |
| `Mono.Cecil`, `peek.sh`, `unbundle.py` | 01, 04, 06, 08, 14, 16, 17, 18 |
| recovering source, IL diffing | 14 |
| `LevelEntity`, `GenericEntity`, level variables | 17 |
| `ChatController`, `PlayerData`, `Playerlist` | 19 |
| `Shader.Find`, `DynamicText`, world text | 02, 13 |
| `ComputeShader`, `ComputeBuffer`, `Graphics.DrawProcedural` | 21 |
| no `DrawMeshInstanced`, no `ComputePenetration`, 65535-vertex mesh | 21 |
| `CodeAnimo.GPGPU`, `SurfaceWaves`, `Buoy`, `BuoyancyManager` | 21 |
| `System.Threading`, worker threads, `Stopwatch` | 07, 21 |
| many particles, granular, PhysX body budget | 21 |
