# Rendering the scene yourself: cameras, render textures, drawing to the window

Found making Besiege render stereo eyes for a VR helper app. Nothing here needs VR;
it is what any mod rendering the scene a second time — a picture-in-picture, a
minimap, a camera feed — runs into. Linux player, OpenGL 4.5, Unity 5.4.0f3.

## Drawing to the window after `WaitForEndOfFrame` does nothing

The usual recipe for a full-window overlay — coroutine, `yield return new
WaitForEndOfFrame()`, `RenderTexture.active = null`, `GL.PushMatrix`,
`GL.LoadPixelMatrix`, `Graphics.DrawTexture` — **draws nothing** on Besiege's Linux
player. No error, no log line; the pixels simply never reach the screen, with either
pixel-matrix orientation. Measured by capturing the window from outside and reading
the pixels back.

**`OnPostRender` of a camera of your own does work.** A camera that renders nothing
itself and only hosts the callback:

```csharp
Camera cam = go.AddComponent<Camera>();
cam.clearFlags = CameraClearFlags.Nothing;
cam.cullingMask = 0;
cam.depth = 1000f;          // after every game camera
go.AddComponent<MyCompositor>();   // OnPostRender: GL.PushMatrix; GL.LoadPixelMatrix(); Graphics.DrawTexture(...); GL.PopMatrix
```

`GL.LoadPixelMatrix()` with no arguments is bottom-left origin; convert a top-left
rect with `y = Screen.height - y - height`.

**A camera's render texture is not opaque, and `DrawTexture` blends.** The main camera
renders deferred and leaves alpha well below 1, so a render texture drawn with
`Graphics.DrawTexture`'s default material lets whatever the window held show through —
here a ghost of the full-size HUD across the picture. Draw it with a material on
`Hidden/BlitCopy` (on the player's always-included shader list, so `Shader.Find` gets it),
which writes colour without blending. **BlitCopy samples the other way up** from
DrawTexture's own material: pass the rect flipped, `new Rect(x, y + h, w, -h)`. Both
measured.

**Nothing clears what no camera draws.** Squeeze the game's cameras into part of the window
(below) and the rest keeps its last contents indefinitely. Paint it yourself —
`DrawTexture` of `Texture2D.blackTexture` through the same opaque material.

`WaitForEndOfFrame` is still the right place to *render* — every game camera has its
final transform by then — just not to draw to the window. Render into textures there,
draw them from the compositor camera next frame.

**Drawing into a render texture there does work.** Set `RenderTexture.active` to a texture of
your own after `WaitForEndOfFrame`, then `GL.PushMatrix`, `GL.LoadPixelMatrix()`,
`Graphics.DrawTexture` through the BlitCopy material as above: the pixels land, the same way up
as on the window. So a picture that something else consumes at once (a native plugin's render
event, `GL.IssuePluginEvent` with that texture still active) can be finished and handed over in
the same frame, and the monitor gets it from the compositor camera a frame later. Besiege VR
did this to take a game frame off the headset's latency.

## A frame cap, or any sleep between frames, makes the next frame slower

`Application.targetFrameRate`, and any other wait that sleeps (a condition variable in a native
plugin), let the main thread's core go idle for the rest of the frame. On an Intel desktop
(i5-8600K, intel_pstate powersave) a few milliseconds idle reaches C8-C10, which flush the
caches, and the frame after runs cold: every section of the frame took longer, a camera render
2.5 ms instead of 1.6, and about two frames a second ran 1.5-3 times their length, on the CPU the
whole time (`/proc/thread-self/schedstat`: running, not queued). Uncapped, or capped far above
what the game needs, the same frames were fast. Waiting by spinning (`pause` in a loop) held a
steady 90 fps with almost no long frames; sleeping until 2 ms before the deadline and spinning
after brought most of the long frames back. Costs half a core. Matters to anything that must hit
a frame deadline (a VR headset); a desktop game at 60 fps hides it.

How to see it: read the main thread's `/proc/thread-self/schedstat` (ns on a CPU, ns waiting for
one) at the start and end of a section. Running for nearly all of a long section means the CPU
itself was slow or the driver spun; blocked time means a real wait.

Timing the player's GL calls from outside: an `LD_PRELOAD` that defines `glXSwapBuffers` is never
called. The player looks GL up with `dlsym` on libGL's handle, so the preload has to define
`dlsym` too (get the real one with `dlvsym(RTLD_NEXT, "dlsym", "GLIBC_2.34")`, falling back to
`"GLIBC_2.2.5"`) and hand back its own `glXSwapBuffers` and `glXGetProcAddress(ARB)`. Log to a
file: what the preload writes to stderr did not appear in the launch's output. The swap itself
was cheap (0.27 ms on average through Xwayland, NVIDIA).

## `Camera.Render` on the game's own cameras, then put them back

Copying a camera (`CopyFrom`) does not copy its image effects, and the main camera
carries several (`EdgeDetectEffectNormals`, `AntialiasingAsPostEffect`, bloom). Render
the game's cameras themselves instead, in depth order, into one texture:

- save each camera's `localPosition`, `localRotation`, `rect`;
- set `transform.position/rotation` to your pose (not `worldToCameraMatrix`: fog and
  effects read the transform), `targetTexture`, `rect = (0,0,1,1)`, and a
  `projectionMatrix` if you need one;
- `Render()`;
- restore `targetTexture = null`, `ResetProjectionMatrix()`, `rect`, and the **local**
  pose. Restoring world poses in depth order breaks when one camera is another's child
  — a parent restored after its child moves the child again. Local poses are
  order-independent.

Done within one `WaitForEndOfFrame`, the game never sees the change. Runs without error
on the title screen; image correctness in a level still to confirm.

**A custom `projectionMatrix` is not enough for the level's image effects.** `Main Camera`
in a level carries `VolumetricFogAndMist.VolumetricFog`, `ColorfulFog`, `PlanarReflections`
and `RipplePostProcessing`; the fogs rebuild each pixel's world position from
`Camera.fieldOfView` and `aspect`. Render with a wider matrix (a VR eye, about 100 degrees)
while those stay at the game's 45 and the fog lands in the wrong place: a band at the horizon
that slides as the view turns, distant terrain fogged out when looking down. Set
`fieldOfView` and `aspect` to the matrix's size first (setting them resets the matrix), then
the matrix; put `fieldOfView` back and call `ResetAspect()` after.

## The title screen is all orthographic

`vr dump`-style inventory, `TITLE SCREEN`:

| Camera | depth | mask | clear | ortho |
| --- | --- | --- | --- | --- |
| `Main Camera` | -1 | `0xFF77DDDF` | Color | yes |
| `Title CAm` | 0 | layer 19 | Depth | yes |
| `HUD Cam` | 1.16 | layer 13 | Depth | yes |
| `FileBrowserView Cameras/Blur Camera (Late)/cam` | 1.3 | none | Depth | yes, inactive |
| `FileBrowserView Cameras/HUD Cam (Late)` | 1.5 | layer 19 | Depth | yes, inactive |

So "every perspective camera" is empty there; a mod filtering on `orthographic` needs a
fallback. Root canvases: `UIFactory` (layer 0), `JournalCanvas` (layer 5, order 10),
`FileBrowserView/Tabs` (layer 19), all Screen Space - Overlay.

## Squeezing the game into part of the window

Two changes move the whole game view and interface into a sub-rectangle, and the
result looked right on the title screen:

- nest every camera's `rect` inside the target viewport (`x' = vx + x * vw`, …);
- switch every root canvas from `ScreenSpaceOverlay` to `ScreenSpaceCamera` with a
  camera of yours whose `rect` is that viewport. An overlay canvas always covers the
  whole window and has no viewport to move.

Reconcile both every frame and remember originals — cameras and canvases come and go
with scenes (see [08](08-block-lifecycle.md), *reconcile, do not react*). Mouse
hit-testing inside the moved view: not yet checked.

## Finding Besiege's menus on screen

The in-game interface is mostly mesh UI under one scene object, `HUD`, drawn by the
orthographic `HUD Cam`. **Each menu is a direct child of `HUD`**; in the level editor:

| Child | What it is |
| --- | --- |
| `TopBar` | the top toolbar |
| `BottomBar` | the block bar |
| `Snap left` | the Level Editor window |
| `ZONE COMPLETE` | a banner — active, with renderers, **all the time** |
| `RETURN_TO_MENU` | the pause menu (Escape): main menu, achievements, options, quit |

and some fifty more, most inactive (`FileBrowserView`, `OptionsMenu`, `SKIN PACK
WINDOW`, the warnings) or drawing nothing. A child's screen rectangle is the union of its
renderers' bounds projected through the topmost camera whose mask has their layer (the
recipe in [05](05-docking-a-window.md)).

Three things make that rectangle wrong as it stands:

- **Off-screen parts.** `BottomBar`'s renderers span about fifteen screen widths — every
  block in the game, laid out in a strip — and `TopBar`'s three. Clip to the screen.
- **Menus that are shown but invisible.** `ZONE COMPLETE` stays active with enabled
  renderers covering the whole screen, and a uGUI `GenericUIPopup` likewise.
  `Renderer.isVisible`, the material's `_Color`/`_TintColor` alpha, and parent
  `CanvasGroup` alpha **all failed to rule them out**. What worked is looking at the
  pixels: draw the menus over a solid clear colour and a menu whose own area (minus the
  smaller menus inside it) is all that colour has nothing to show.
- **Hit-testing the topmost.** A full-screen invisible overlay is topmost everywhere, so
  "which menu is under the mouse" wants the *smallest* rectangle containing the point.
- **Backdrops inside a menu.** `OptionsMenu` carries a full-screen `BG` (50×22) and `BLUR`
  quad of its own, the title's `Mod List` a `BLUR` (35×33) beside its window-sized `bg`. The
  union is then the whole screen, and the window is lost with the invisible overlays. Leave
  out any one renderer that covers most of the screen; what is left is the window.

On the title screen the same windows are **scene roots**, not under `HUD` (there is none)
nor `HUD Cam`: `OptionsMenu` (`MainOptionsMenu`) and `Mod List` (`InternalModding.UI.ModListUI`,
mesh UI despite the namespace: `MeshRenderer BG`, `UIScrollbar`, `DynamicText`). Find them
by name with `GameObject.Find` (active objects only, so open ones) and a null parent.

**The block mapper is one `HUD` child, too big to measure whole.** `BlockMapper.CurrentInstance`
sits under a `HUD` child that also holds the mapper's off-window parts; measured whole it came out
about twice the window's width (1464 px for an 875 px window at 4K). Measure the window by its
tallest renderer named `Background` ([05](05-docking-a-window.md)), and walk up from
`CurrentInstance` to its `HUD` child to know which child to leave out of a per-child scan.

**A hovered button is 1.4 times its size.** `ScaleOnMouseOver` (on most of the title's and
menus' buttons) scales `objToScale` by `sizeScaler` (1.4) while the mouse is on it and back to a
private `startScale`. Measured as it stands, a window changes size as the pointer crosses its
buttons. Shrink each such renderer's bounds about the scaled transform's pivot by rest / now
(`startScale` read by reflection) and leave the transform alone: setting it back to rest for
the measure and restoring it in the same frame crashed the player in Unity's transform code
during the level editor's load, twice. `startScale` is `objToScale`'s, which is often a child (the
level editor's buttons): compare it with that transform, not the button's own, or every button
reads as grown.

**A button's click area can be widened without touching it.** Unity's mouse events
(`OnMouseOver`, `OnMouseDown`, what every `ClickBehaviour` listens for) go to the object whose
collider the ray hits, so a second `BoxCollider` added to the button's own object widens what
it takes, nearest hit winning. Besiege's small corner buttons (set on ground and reset rotation
on the move and turn tools, `MiniGroundTool` and `RefreshIcon`, their children; the level
editor's `ResetRotation` and `EditGrid`, siblings of `Rotate` and `Grid`) already stand nearer the
HUD camera than the big button, so a box from the small one out to the big one's corner takes
the corner. `GetComponent<Collider>()` still returns the first, original collider.

**A masked list measures as everything in it.** The title's mod list draws its rows with
`Custom/Stencil/*` shaders, clipped by a `UIMask` renderer (shader `Custom/Stencil/Mask`); the
rows' bounds run far below the window and grew it as the list scrolled. Count a stencil-shaded
renderer only inside the union of the mask renderers' rectangles.

**`DestroyConfirm` is the "clear your machine?" question** (the bin in the tools bar,
`BinButton`): a `HUD` child, inactive until asked, `BG` with a click-catching collider and a
`BLUR`, ✓/✗ as `BinActualButton`s. Its two lines of text are named `TooltipText`: code that
treats anything called "Tooltip" as a tip takes the question's text for tips.

**Tips are put where they fit the monitor, not the screen's edge.** The level editor's window
(`Snap left`) sits at the left edge and its tips open to the left of the button, so "RESET
ROTATION" starts about 120 px off screen and is cut on the monitor too. A tip drawn on its own
can be moved onto the screen for that render (through the orthographic `HUD Cam`; the uGUI
camera, perspective, sees layer 13 as well and moved it three times too far) and put back.
The settings fold-out (`Settings (Fold Out)`) likewise reaches 140 px above the top: clip
measured rectangles to the screen before mapping pointer positions onto them.

**Menus overlap in the window, and the one nearer the camera takes the click.** All of `HUD` is
one orthographic camera; a click goes to the nearest collider under the mouse, not to the menu
drawn on top. Anything you move towards the camera (lifted toolbar buttons, a fan of them) then
steals clicks from a window that opens over it later (the pause menu, options, the mapper), even
where the window is drawn on top. If the two can overlap, send the moved colliders away while the
mouse is on the window. Likewise, cutting one menu's picture out of a render of all of them and
pasting it back into a shared texture blanks whatever it overlaps: give each its own texture.

## Steering the game's mouse picking without moving the mouse

Every world pick in Besiege is `camera.ScreenPointToRay(mouse)` and a physics raycast:
`AddPiece.Update` (placing and hovering blocks, via its `mainCam`), `LevelEditor.LateUpdate`
(`MouseOrbit.cam`), `TransformTool.CastMouseRay` and `SelectionTool` (`Camera.main`), the
key mapper, the god tools, `Modding.Game.BlockEntityMouseRaycast`. All the same camera.

`ScreenPointToRay` **honours an overridden `worldToCameraMatrix` and `projectionMatrix`**
— measured: with the main camera's view set to look down an arbitrary ray, the ray the
game computes at the viewport centre matched it to 0.00°. So a mod that can put the mouse
on a known pixel (from outside, or by the player) can aim all of the game's picking along
any ray, without touching the transform `MouseOrbit` drives, by giving the camera a small
viewport around that pixel, a narrow projection and the view matrix of the ray. Set
`cullingMask = 0` while it is aimed so it draws nothing, and put mask and matrices back
before anything renders from that camera for real. **Zero the main camera's mask only.** The
move, rotate and scale handles are `TransformTool : ClickBehaviour` on `3D Hud Cam`'s layer,
picked by Unity's mouse events, which raycast with each camera's culling mask: with every
camera's mask zeroed the picks above worked and no handle could be grabbed.

**The ray starts on the camera's `nearClipPlane` property**, not on the near plane of
the overridden projection. With Besiege's main camera at 1.54 the picked ray began 1.54
units down the aimed one, missing everything closer. Stand the view that far behind the
ray's origin.

Nothing in Besiege resets those matrices each frame, with one exception:
`MouseOrbit.ApplyApproxOrthographic` / `ClearApproxOrthographic` set and reset the main
camera's projection for its approximate-orthographic view.

## Dragging the move and turn handles with a redirected pick

The handles' drag is not a pick per frame. `TransformTool.OnClickDrag` (public, from
`ClickBehaviour.LateUpdate`) returns unless `InputManager.CursorPosition()` differs from its
private `lastMove`, so with the mouse parked on one pixel the drag runs only when the mouse
happens to move, and then all at once. Moving (`CastMouseRay`): the picked ray meets a plane
through the handle (`movePosition`) whose normal is **`Camera.main.transform.forward`** — the
transform, not the overridden matrices — and the hit, less the grab's `clickOffset`, is projected
on the axis. A ray from anywhere but the game camera can meet that plane almost edge-on, and a
small turn throws the block metres. Turning (`GizmoDragRotate`): the angle is
`Input.GetAxis("Mouse X"/"Mouse Y")` · `dragAxis` · 10, the mouse's travel, not the ray's.

A mod steering the pick can drive the drag itself: find the held handle as what the mouse went
down on (`SendMouseEvents.m_MouseDownHit[i].target`, private, cheap; the handles are not under the
`ScaleRelativeToCamera` gizmos), check its private `wasClicked`, and with the pick aimed set
`lastMove` off the cursor and call `OnClickDrag` yourself — for a move with the camera's transform
turned for the call to face your ray and `clickOffset` taken again with it (the translate tools
declare their own private `GetMouseOffset`; look it up on the instance's type); for a turn after
adding your own angle with the public `RotateGizmoAround` and to the private `deltaAngle`. The
game's own call that frame then sees no cursor move and returns. Mirroring is a click
(`UseDragTool` false). The level editor's `Entity*Tool`s are the same `TransformTool`.

## The block outline is a second render from `Camera.main`'s view

The hovered and selected blocks' outline (and level objects', `EntityVisualController`) is
cakeslice's `OutlineEffect` on the main camera, on by default (`StatMaster.outlineBlocks`,
`showOutline`). `BlockVisualController.SetHighlighted` calls `UpdateOutline(2)`, which enables
the block's `cakeslice.Outline`s; `OutlineEffect.ToggleOutline` counts them and enables the
effect only while there is one. Its `LateUpdate` (public) remakes `renderTexture` and
`extraRenderTexture` (public; `RenderTextureFormat.Default`, depth 16) whenever their size is not
`sourceCamera.pixelWidth × pixelHeight`, copies the source camera onto its own `Outline Camera`
(a disabled child of it: `CopyFrom`, clear to black, mask 0), rebuilds a command buffer drawing
every outline whose layer is **in the source camera's culling mask**, and renders that camera
into `renderTexture`. The main camera's `OnRenderImage` then traces the edges of that texture
over its picture.

So rendering the main camera from anywhere else (a headset's eye, a second view) traces the
outline of the game camera's view at the wrong place, and a mask changed during the frame (a
redirected pick, above) leaves the buffer empty. Before your render: put the mask back, swap your
own two textures, **already at the camera's current pixel size**, into `renderTexture` /
`extraRenderTexture`, then call `LateUpdate` (its command buffer now targets yours), give
`outlineCamera` your pose and projection and render it into yours; render the main camera; put
the game's textures back.

`LateUpdate` never frees the pair it replaces. Called at a size other than the game's own call
sees each frame (the game's textures in place, the camera at your target's size; the game's call
at a changed viewport), the two calls remake two textures each, every frame, and the leak takes
the player past its address windows within a minute ("Using memoryadresses from more that 16GB
of memory", then gone). A camera with an empty viewport (rect 0) makes 0-size textures:
`outlineCamera.Render()` then logs "RenderTexture.Create failed" every frame. The private
`commandBuffer` set to null makes `LateUpdate` return at once; put it back before your own call.

## A camera rendering to a texture gets no mouse events

`UnityEngine.SendMouseEvents.DoSendMouseEvents` skips any camera whose `targetTexture`
is set (when called with its skip-render-texture argument, as the player's input step
does) and any whose `pixelRect` does not contain the mouse. Besiege's own interface — the
file browser, popups, most buttons — is colliders answering `OnMouseOver`, so pointing
the HUD cameras at a render texture makes it deaf. Read from the IL of the shipped
`UnityEngine.dll`.

To have the interface in a texture *and* clickable, leave the cameras on the screen with
their own viewports, and render them a second time into the texture: set `targetTexture`,
call `Render()`, clear it again, all at end of frame.

If what they draw on the screen is going to be covered anyway, do not pay for it twice:
`Camera.onPreCull += c => { if (c is one of them && c.targetTexture == null) c.cullingMask = 0; }`
and `Camera.onPostRender` puts the mask back. Culling happens after `onPreCull`, so the
render draws nothing; mouse events read the mask outside rendering and still work.
Measured: 61 → 95 fps at 4K for Besiege's HUD cameras. Remember the masks per camera and
restore every one in `onPostRender`.

## A RenderTexture you copy into dies when the game goes fullscreen

Besiege applies its resolution setting once the title has loaded ("requesting fullscreen
3840 x 2160" in Player.log). Unity then drops the GL texture of every RenderTexture:
`IsCreated()` turns false and `GetNativeTexturePtr()` returns 0. A camera rendering into one
recreates it on the spot, so an eye or interface texture you render into carries on, with a
new native pointer. `Graphics.CopyTexture` does not: with such a texture as its destination it
logs "Graphics.CopyTexture could not find destination GL texture object. Maybe it is a
RenderTexture that is not created yet?" every call and copies nothing, so whatever was cut out
into its own texture stayed black for the rest of the session. Before using a cached
RenderTexture as a copy destination, `if (!rt.IsCreated()) rt.Create();`.

A mod that comes up after that switch never sees it; Besiege VR hit it only once VR started
before the title had settled. Anything that keeps a texture's native pointer must read it
again each frame for the same reason.

## The player pauses when its window loses focus

Observed, not read from the game: with another window focused, a mod polling every
frame (here, `UnityWebRequest` to a local helper) stopped dead — no requests, no log
lines, process still alive — and a real-time timeout in it fired. That is Unity's
behaviour with `Application.runInBackground` false. A mod whose player is looking at
something other than the game window — a headset, a second screen — sets it true while
it needs it and puts the old value back after. Confirmed: with it set, focusing another
window left the polling at full rate.

## `UnityWebRequest` polling a local process keeps up with the frame rate

One request in flight, the next started the moment one finishes:

```csharp
if (req != null && !req.isDone) return;        // also: Abort() after a real-time timeout
if (req != null) { /* req.isError, req.responseCode, req.downloadHandler.data */ req.Dispose(); }
req = UnityWebRequest.Get("http://127.0.0.1:47811/frame"); req.Send();
```

Against a small C++ server on loopback this made ~146 requests a second with the game
at 146 fps: it runs as fast as the frame loop polls it. 5.4 names: `Send()` (not
`SendWebRequest`), `isError` (not `isNetworkError`). It is the only network API the
blacklist leaves ([01](01-loader-and-blacklist.md)), and the way a mod talks to a
native program it cannot load.

## The orbit camera pushes itself in front of your colliders, unless they are named "Floor"

`MouseOrbit.LimitDistance` keeps the camera out of the scenery by `Physics.SphereCastAll` from the target
towards the camera against `environmentMask` = `0x31000001` — layers 0, 24, 28 and 29 — and moves the
camera in front of the first hit. It skips a hit that is a block, a non-kinematic body, very small,
**a collider whose GameObject name contains `"Floor"`**, or one tagged `Cannonball`, `Projectile` or
**`CamIgnored`**. Anything a mod puts on those layers for machines to stand on — a deformable ground's
collider is on the floor's layer by necessity — yanks the camera in close whenever it comes between,
until it is named or tagged out. Name the GameObject with "Floor" in it (cannot fail), and set the tag in a
`try` (setting a tag the project does not define throws).

## Middle-click focus is a click, not a press; `F1` resets the camera

`MouseOrbit` takes the focus key (`Scheme.General[5]`, the middle mouse button) on press and
re-targets on release (`ProcessFocus` → `GetTarget`): `Camera.main.ScreenPointToRay(cursor)`,
`RaycastAll` against its `LayerMask`, nearest hit wins, then the hit's Rigidbody (or the collider)
becomes the target. Held longer than `maxFocusTime` (0.3 s, **scaled** `Time.deltaTime`) or with the
cursor travelling over 200 px, the focus is dropped silently. Anything that sends it — a controller
stick, a macro — must send a short click, not mirror a held button. Level scenery is mostly off
that mask: middle-clicking a windmill does nothing on a monitor too. The camera reset is
`F1` (`ResetCameraButton`, `Scheme.General` `ResetCamera`, non-rebindable, ignored while
`StatMaster.stopHotkeys` or `inMenu`), calling `MouseOrbit.ResetCam()`.

## Re-aiming the game's thumbnail camera

The load screen's thumbnails are taken by `ThumbnailCreator` (one in the scene, inactive with the screen;
`Resources.FindObjectsOfTypeAll`), right after the machine file is written: `PrepareCamera` stores the
camera's position, rotation, fov, culling mask and clip planes, aims it at the machine, `Camera.Render()`s
`thumbnailCamera` (public) into a texture, and `RestoreCamera` puts every one of those back. So
`Camera.onPreCull`, which fires for a manual `Render()` too, can re-aim it for that one picture: set the
transform, mask and clip planes there, and the game restores them itself (neither the camera's projection
nor its view matrix is set by hand, so re-aiming the transform is enough). The capture comes after the save
screen has closed, so a flag set in `XmlSaver.OnSave` to mark "this render is the thumbnail" must live a few
seconds, not until the screen closes. Meshes the mod draws with
`Graphics.DrawMesh(..., camera: null)` may not have been submitted yet in a frame where the save happens
partway through `Update`; submit them for that camera from the same `onPreCull` callback.

## Recolouring a game particle system: start colour, not the material's tint

The stock particle shaders (`Particles/Alpha Blended` and kin, which the game's own effects
use — a wheel's `WheelSmoke` dust among them) draw a particle as its colour times twice the
material's `_TintColor`. The two are not alike to change. `ParticleSystem.startColor` (5.4's
property) is copied into each particle when it is emitted, so setting it changes only what is
made from then on. `_TintColor` is the material's, and the material draws every particle the
system has: changing it recolours the whole cloud already in the air, that frame. A mod that
swapped the tint as a wheel crossed from one ground to another made the wheel's entire trail
flash to the new colour. Set the tint once to a neutral grey (0.5, 0.5, 0.5, 0.5, under which a
particle is exactly its own colour), fold the old tint into the colours you emit instead
(`colour * tint * 2`), and put the tint back when you let the system go. `r.material` on the
renderer gives that system its own copy, so the change stays on the one effect.

Particles/Alpha Blended is also the cheap route to a soft particle of your own: a texture made
at runtime (white, alpha falling smoothly to zero at the rim) on camera-facing quads built into a
dynamic mesh, with the same neutral tint, needs no bundle and no shader of your own.

## The title screen is a 3D scene behind orthographic cameras

`TITLE SCREEN` draws real meshes — planets with colliders, 3D `TextMesh` labels — through
three orthographic cameras at one pose, (0, 0, -5.8) looking down +Z: `Main Camera` (size
5.6, clears colour, depth -1), `Title CAm` (layer 19, the logo, size 3.72, clears depth) and
`HUD Cam` (layer 13, MODS / ACHIEVEMENTS / cog, size 3.72). Drawn in perspective from behind
that pose (orthographic flag cleared for the render — setting it resets the projection, so
clear it first) the planets hold together in stereo. The logo and buttons do not: they are
children of the `HUD Cam` object (`TITLE BIT`, `AlignTopRight`, `AlignBottomRight`, plus
`TOOLTIPS` and a full-screen `FADE`; since v1.91 `TITLE BIT` also holds the bottom-left store banner
`DLC WISHLIST` (`OpenSteamStore`) and a one-time `TB Announce Window` (`AnnouncementWindow`), far from
the logo, so measuring `TITLE BIT` whole spans the screen's left half), and the aligners put them back in the corners of
whatever their camera's view currently is, every frame — so in perspective they cling to
the edges of the picture whatever you do with the camera. Treat them as screen-space UI.
`HUD Cam` has one more child, `Quad Big`: the planets' glow shafts (`MenuPlanetGlow`, additive,
about 5000 × 6000 pixels, layer 19), so `Title CAm` draws it *with the logo*. Cut the logo or a
corner menu out of the interface and the glow comes with it as a haze behind; hide the
siblings, not just the backing plates (there are none: the logo is one alpha-blended quad,
the corner items font `TextMesh`es and icon quads).
The planets sit under `Mover/MAIN`. What spins when the player drags with the right button is
the `PlanetRotateMouse` there whose `Rigidbody` is not kinematic (torque, its own drag stops it;
set `angularVelocity` to spin it yourself): find it by that type, `MAIN.Find("Planet collider")`
gave null. Its children (the level editor's moon, the multiverse) turn with it; the sandboxes'
statue and `DLCS` are `MAIN`'s children and stand still. The scene's depth (about 4.3 units in front of the
camera) is easiest found by raycasting down the orthographic view, since planets have
colliders.

Clicks there are **Unity's own mouse events**, not Besiege's raycasts: planets are
`IslandController : ClickBehaviour` (`OnMouseOver` → `OnCursorOver` → `OnClickReleased`
loads `levelToLoad`), MODS is `InternalModding.UI.ModListUI` with a `SimpleUIButton`.
SendMouseEvents casts from every screen camera through its viewport with the camera's
**culling mask** (and `eventMask`), so redirecting picking by zeroing a camera's mask — fine
for levels, where Besiege raycasts with its own masks — makes the title unclickable. Keep
the mask; whatever the camera then draws in its corner gets painted over anyway.
`ScrollToZoom` can change a title camera's `orthographicSize`.

**The flat sky is two kinds of renderer**: `STARS BG` (texture `Starfield`) and the
`Bg GlowPlanet*` glows (`Particles/Additive`), seven in all; hide them for a sky of your own.
The expansions' worlds (SKY PLATEAU, SANDBOX, BARREN EXPANSE, `SandboxButtonMover`) are under
`Mover/SANDBOXES`, beside `Mover/MAIN`, inactive until the statue (`Mover/MAIN/SANDBOXES`) is
clicked; then `Mover` turns the view to them.

**A world's islands are scenes of their own** (`LevelSelect`, `LevelSelect2`..`4`,
`LevelSelectWater`; the planet's continents are `IslandController`s loading them). There the
camera is `CamRotate/Main Camera`, orthographic size 32, **pitched 28° down** (rot 28.2, 351.7,
0); taken whole as a viewpoint, the islands tilt forward. Under `HUD Cam` (layer 13):
`KingdomName` (the isle's name, banner and ruler), `BackArrow`, the objectives counter, and one
`<LEVEL> TT` per level ("COTTAGE TT", "WINDMILL TT"...) — the level's name, number and
objectives, shown while the pointer is on that level's island.

**A level on the islands is picked by its island's flat top only.** Each level (`MAP 2/LEVELS/
<name>`, e.g. "Trial Rise") is a Rigidbody with `LoadALevel`, `IndividualProvinceController`,
`HighlightOnMouseOver` and `Tooltip`; its only collider is the island's top ("Green", a
MeshCollider under `islandLowPoly1_old`). The castle, flags and figures on it have none. Seen from
Besiege's camera, straight down 28°, that top is under everything drawn; seen from anywhere lower,
rays through the buildings miss it and pick the island behind. One trigger `BoxCollider` per level,
parented under the level's Rigidbody, fixes it: as wide as the top's collider bounds, from a
little below it (the rock pillar's rim, where people point from a headset) up to the highest mesh
whose middle stands over the top (leave out planes wider than the island and particle
renderers). Boxes round each mesh, and before that one box round island, pillar and every
neighbouring prop, reached over the levels behind and took their clicks. SendMouseEvents sends to
the hit's Rigidbody's GameObject, and Besiege leaves `Physics.queriesHitTriggers` on. The `TT`
names are not the object names (Trial Rise's tip is "Marksman's Pass").

**SendMouseEvents casts only as far as the camera's `farClipPlane` property**, whatever
projection you set. A viewpoint stood back behind the camera (a headset's, a third-person one)
needs the far plane raised for the pick as well as for the render, or the far levels are beyond
the ray.

**The islands' sea is a plane about a kilometre across** (`Floor`; material `Water 1` on Ipsilon
and Tolbrynd, the world's own on Valfross and Krolmar, shader `Custom/Reflective/Bump Rim`), at
y −6.4. Besiege looks down on it; seen level, its edge is a line well below the horizon. A copy
under it with the same mesh and materials, a dozen times as wide, runs it to the horizon if the
far plane reaches. Krolmar's `Main Camera` carries a 1.2 km `FOG SPHERE` (Standard, grey) and a
`Fog Volume Dark` (`Hidden/FogVolume`, 900 units) that the game's 146-unit far plane keeps out of
sight; push the far plane out and they fill the sky. Krolmar's `KingdomName/TITLE` picture
(`Particles/Alpha Blended`) has a translucent grey background, up to 0.26 bright over black.

**Measuring a menu by its renderers: skip zero-size bounds.** An empty DynamicText (the level
title's `r_title_3` when there is no third line) has bounds of zero size at a point far off the
screen (y = -2160 px). Clipped to the screen it still stretches the union to the screen's edge.
Particle systems in a menu (the level title's dust, 14 m in front) mislead the same way.

**A resolution below the screen's is stretched, not windowed.** Fullscreen at 2560 × 1440 on a
3840 × 2160 screen, Unity 5.4 on Linux kept a screen-sized X window and rendered into a 2560 ×
1440 framebuffer; `Screen.width` and `Input.mousePosition` are in those pixels, the X pointer
in the window's. Anything that injects mouse events (XTest) or reads the X pointer has to scale
by window size / `Screen` size, or clicks land at that ratio of their place.

**The title's other click targets are smaller than what they draw.** The expansions
(`Mover/MAIN/DLCS/SPACE DLC`, `WATER DLC`, each `SandboxToggleButton` with a Rigidbody) take the
mouse on a SphereCollider at their origin, and the water world is drawn metres away from it. The
multiverse's black hole (`black hole 3`, a `StartGameButton` to the multiplayer scene) has a
SphereCollider far smaller than its swirl. A trigger box round each one's mesh renderers, under its
Rigidbody, makes what is seen clickable. `GameObject.Find("black hole 3")` returned null in the
running title; finding it through its `LookAtCamera` component worked.

**`LookAtCamera` turns +Z at a camera chosen once.** `Start` takes `AddPiece.mainCam` if there is an
`AddPiece`, else `Camera.main`; `Update` calls `transform.LookAt(cam)` (or, with `lookAtPlane`, at
the point on the camera's forward plane). Billboards built from it, like the black hole's three
quads at different depths, come apart into separate planes seen from any other place: turn the
object to the new viewer for that render and put it back. A billboard offset from what it lights
does not survive a new viewer either: the Broken Beyond's sun glow (`SPACE DLC/Sun/Quad`) sits 0.8
units behind the sun along the flat camera's line, so from anywhere else it stands off the sun. Put it
on the line from the new viewer through the sun, at the same depth behind it, and face it to the viewer.

**The expansions' title worlds are gone when not owned.** `SPACE DLC` and `WATER DLC` carry
`BesiegeDlc.DestroyOnMissingDlc`. Anything that collects the title's worlds must take whichever are
there; code that needed both found none for a player without them. Look them up once a scene, not
every frame while they are missing.

**The level prefabs are in memory on the title.** The boot scene's assets are loaded before the title:
`Resources.FindObjectsOfTypeAll<GameObject>()` finds `SheepV2` (parent `Animals`, `scene.IsValid()`
false) with its mesh at `sheep/Vis` (material `SheepBody`, texture `SheepNew`). Copy the mesh and a
`new Material(...)` onto a fresh object rather than instantiating the prefab, which brings its AI,
Rigidbody, sounds and fire. Its texture is not readable: `Graphics.Blit` it into a temporary
RenderTexture and `ReadPixels` that into a new `Texture2D` to recolour it (the light unsaturated
pixels are the wool).

**The planet turns by torque.** `PlanetRotateMouse` (on the title's `Mover/MAIN/Planet collider`,
and on the islands' `CamRotate`, the camera's parent) adds torque `(MouseY, -MouseX, 0) × speed ×
smoothDeltaTime × 125 × sensitivity / 100` to its Rigidbody in FixedUpdate while the rotate-camera
key (right mouse) is held, plus a small constant torque, so the islands' camera drifts by itself.
Setting the Rigidbody's angular velocity spins it the same way; its angular drag stops it.

**What a planet or continent is shows from `HUD Cam/TOOLTIPS`.** One child per thing (`IPSILON
TOOLTIP`: name and "Conquered", `SANDBOX Tooltip`, locked ones), always active; the `Tooltip` on
the hovered object (its `tooltipParent`) switches that child's renderers on and fades them.
Measure it by its enabled renderers.

**`HUD Cam` has full-screen colliders**: `BLUR` (25×12) and `CanvasBackCollider` (50×22),
flat boxes 3.8 units in front of it. SendMouseEvents walks the screen cameras in depth order
and keeps the hit of the *last* one that has one, so `HUD Cam` (depth 1.16) wins over `Main
Camera` (-1). On a flat title they do no harm; re-aim the picking somewhere else (a
controller ray from the planets' camera) and the HUD camera, still casting at the same mouse
pixel, hits its click-catcher first and the planets never get the click. Set every other
screen camera's `eventMask` to 0 for as long as the redirected pick should reach the world,
and put it back after.

**"Join our community" follows `Camera.main`, not the camera that draws it.** It is a
`DynamicText` (DynamicText.dll, under `AlignBottomRight`). Its public `cam` is set to
`Camera.main` once (the title's `Main Camera`), and every `Update` in which that camera has
moved it pixel-snaps its own position — `cam.WorldToScreenPoint`, round, `ScreenToWorldPoint` —
and recomputes its font size from the camera's `orthographicSize` or `fieldOfView` and
`pixelHeight`. Override the main camera's view or projection across the game's `Update` (to
re-aim picking, say) and the line jumps to the middle of the screen at another size, without
its own camera having changed. Give it a disabled camera kept to the main camera's real view:
`cam` is only re-read from `Camera.main` when null, and the swap regenerates the mesh once.
Under the planets, `Mover/MAIN/Orbit/Items` (a `Rotate`) carries the moon, the level editor and
the other worlds round the planet; moving `Orbit` moves their colliders with them.
`MAIN/Planet/Moon (off)` is an inactive copy.

**The achievements list is uGUI**, `JournalCanvas/Achievement_UI_List`, whose `BackgroundBlue`
covers the whole screen; measure the window without it. The title's ACHIEVEMENTS button is
`OpenAchievementsList : ClickBehaviour`, which acts on `OnClickReleased` (not `OnMouseUp`), and
calls `GameGrind.AchievementUIList.TogglePanel()`.

## The move, rotate and scale handles size themselves from `Camera.main`

The level editor's and the machine tools' gizmos carry `ScaleRelativeToCamera`: every
LateUpdate their scale becomes the private `initialScale` × the distance from `Camera.main`'s
plane × `objectScale` × fov / 41. Render from anywhere else (a headset's eye, a second camera) and
they are sized for the wrong viewpoint; rescale them after LateUpdate from your own camera's plane.
They are drawn by `Main Camera/3D Hud Cam` (layer 23, perspective, clear flags Nothing) after the
main camera. The main camera renders deferred, so on the monitor its depth never reaches the back
buffer and the handles show through blocks; rendering both into your own texture keeps that depth,
and the handles disappear inside whatever they belong to. Clear depth for `3D Hud Cam`'s render.

`UnityEngine.SendMouseEvents.DoSendMouseEvents` is managed code in UnityEngine.dll: per screen
camera whose `pixelRect` holds the mouse, `ScreenPointToRay`, a distance of
`|(far − near) / ray.direction.z|` (the world z, not the camera's), `RaycastTry` with
`cullingMask & eventMask`; the last camera in depth order with a hit wins. Its private static
`m_LastHit` (`HitInfo { GameObject target; Camera camera }`) says what it hit last frame.

## Moving the toolbars' buttons yourself

Rearranging `TopBar` and `BottomBar` (Besiege VR fans them into arcs) is moving each button's
transform by a screen delta, through `HUD Cam`. What the game does around that:

- **It re-places the bars every frame**, after `LateUpdate` mods: move them in
  `Camera.onPreCull`, by the difference between where a button is and where it should be.
- **A button is a behaviour plus a collider on itself or on a direct child** (the tools keep
  theirs on a child `BG`). Measure by the collider: the drawn area grows with tooltips.
- **The selected block's collider is switched off.** Finding blocks by "has an enabled
  collider" loses exactly the selected one; find them by type (`BlockButtonControl`). A
  disabled collider's `bounds` is zero, so place that one by its transform.
- **Fold-out panels are siblings of their button** under a parent holding both (`INFO`,
  `MORE (old)`, `SettingsContainer`, each with a child `fold out`/`Settings (Fold Out)` full of
  buttons of its own). Move the parent, and never collect buttons from inside a fold-out. The
  settings fold-out is screen-tall; it can only stay where the game opens it.
- **Whether a fold-out is open is its button's `ToggleSettings.settingsOn`** (the one whose
  `settingsParent` is the panel); closing, it slides the panel up by `lerpPosDirection` and only
  then deactivates it. Do not judge it from where the panel's backing is: the info panel's
  `fold out/BG` is sized (`AlignUIBetween`) to end where the bar was, above the button, open or not.
  The open state survives a restart: a test can start with it either way.
- **Advanced building rewrites the tools bar's places** (`AdvancedUIController.Toggle`, from the
  key or the settings toggle): ground tool and eraser swap with mirror and paint, the bounds
  toggle shows, the info button and the bin get new `localPosition`s, and the blocks after the
  build surface are shifted one slot by swapping their `localPosition`s down the sibling chain.
  Anything that moves these buttons must take a place the game writes since its own last move
  as the game's new rest place, or it restores stale places and keeps a stale order.
- **The tools' drop-down panels (move, rotate, mirror) have backgrounds that start at the top
  of the screen**, behind the bar. With the button lower down they show as a strip rising
  above it; shorten them to the button's top.
- **The bars' backgrounds are several pieces** (`BG`, `darker`, `BG (Scaled)` per align group,
  each under half the screen wide; the block bar's `MenuBG`, `TAB BUTTONS/BG` many screens
  wide). Wide strips touching the screen edge are the background; everything else that is not
  a button is a panel and must stay (hiding all non-button renderers hid the skin picker).
- **The skin picker** (`BLOCK BUTTONS/SkinUIHolder`) is a tab on the selected block whose
  `OverlayButton` covers the block; its closed panel hangs below the tab, hidden behind the
  bar and off the bottom of the screen, and opens upwards. Anywhere else, cut what reaches
  below the block.
- **Block search** is `TAB BUTTONS/SEARCH_PARENT/SearchField`: the results are
  `BlockButtonControl` clones in it, the text box its `Background`, `r_Text` and `InputFlash`.
- **During a simulation only** `PlayButton`, `TimeScale`, `ResetCam`, `SettingsButton` and
  `QuitButton` stay active in `TopBar`; the block bar goes.

Moving things **only for drawing** (a panel opened the other way, a tip brought forward) has
to be undone before the game looks again, and when the game looks matters:

- **Much of it is eased from wherever it is** each frame. Leave a part moved and the game's
  easing starts from there; undo at the start of the next frame and it has already drifted.
  Undo at end of frame, after every camera (and any end-of-frame renders of your own).
- **Undo a move by the step you made, not by "put back if untouched".** Restoring a part
  only when it still sits where you left it skips parts the game moved in between (an eased
  tooltip: set-on-ground's, reset-rotation's); a tip lifted 3 units towards the HUD camera
  every frame and never put back was behind the camera within ten frames and never drew.
  Lift each part once (a tip nested in buttons is found from each of them) and subtract the
  same world step after the frame.
- **Some of it is placed after `Camera.onPreCull`**, late in the frame: the info fold-out's
  `Keys`, `COM` and `Aero` are put back in screen coordinates where the bar was, and its
  backing `fold out/BG` is sized to end there. Move those inside `Camera.onPreRender` and put
  them back in `Camera.onPostRender`, per camera; the game runs nothing in between.
- **A transform's layer is not its renderers'.** Those info parts sit on another layer than
  their renderers (13, the HUD's); test a camera's culling mask against the renderer.
- **The interface's stencil masks** (`Align (...)/BG/Mask`, material `Top+Bottom Bar Mask`) cover
  where a group's panels open on the bar, and are themselves drawn (a grey strip under the bar's
  background). A panel drawn elsewhere is cut off at the mask's edge, and the mask cannot follow
  it without showing: give the masked backing an unmasked material of the same colour while drawing.

- **A part moved only for drawing keeps its collider where the game has it**, and the next
  frame's clicks (`SendMouseEvents`, before any `Update`) go there. Put each `BoxCollider.center`
  where its part was drawn when moving the part back, and the game's centre back when it is no
  longer drawn elsewhere. Anything later measured by such a collider must use the stored centre,
  or each frame starts from the last one's drawing and drifts.
  Moving a part's renderers does not move a collider on their parent (the move tool's `Global`,
  `Pivot`, `Linked` hold theirs above their `BG` and icon): place such colliders by their own
  centres. Colliders brought nearer the camera win the click over buttons behind them.
- **Don't hide the game's own renderers with `enabled = false` across frames.** The game switches
  a deselected category's or tool's backing off itself; switched back on by you the next frame,
  it stays on for good. Switch off for drawing only.
- **Turning a button** (about the HUD camera's axis) carries its children, but the game lays some
  of them out in straight screen directions or world positions (the info fold-out's parts, its
  backing's length): those come apart. Keep such a button upright for the game and turn it, with
  everything it carries, only between `Camera.onPreRender` and `onPostRender`.

- **Never switch a renderer off between `Camera.onPreRender` and `onPostRender`.** It has been
  culled into the draw list by then, and switching it off crashed the player (SIGSEGV) on the
  next draw. Shrink it to nothing (`localScale`) for the render instead; switch renderers off
  only before culling (`Camera.onPreCull`).
- **More is placed late than you would think**: a block's tooltip (on its first frame it is
  still where the game had it, then it jumps), the skin picker (placed every frame by where its
  block was on the bar), symmetry's advanced row. Anything you move for those must be done at
  draw time, from where the game has them then. For a block's tooltip, take its block from the
  mouse (the block whose rectangle contains it) and its arrow (`<tip>/Arrow`, tip at its lower
  edge) rather than from where the game put the tooltip.
- **What you place in `Camera.onPreRender` is placed again by every render that frame**, your own
  `Camera.Render()` calls included, from whatever the scene is then. A block's tooltip placed
  afresh in a later render of the same frame (the bar half put back by then) landed up and to the
  left of where the first render had put it, and a picture cropped by the first measure cut its
  name off. Keep the first placement of the frame and put the object there in the later renders.
- **A turned object's screen rectangle from `Renderer.bounds` is its world AABB projected**: a card
  turned 25° measured half again its own size, all of it empty corners. Measure things upright
  if what you crop by is that rectangle.
- **The HUD camera** is orthographic, near 0.3, far 50; the interface sits about 28 units in front
  of it. A panel brought about 12 units nearer drew over the blocks' 3D models; brought to within
  a unit of the near plane it vanished.

What the panels are made of:

- **Move, rotate and mirror:** `<Tool>/BG` (red, behind the selected tool) holds
  `Advanced options`: a plain backing `BG` turned 270° and 624 px tall that runs from off the top
  of the screen to the end of the options, `PositionSnap`/`RotationSnap`, and
  `Global`/`Pivot`/`Linked`.
- **Symmetry:** `SymmetryOptions` is a child of its button, placed relative to it: a cap `BG Top`
  behind the button, `X/Y/Z`, `Pivot`, `Advanced` (placement, select, erase). Closed, the game
  slides it up above the button, which on a monitor is off the screen. The advanced row's
  buttons are placed apart from their own backing `Advanced/BG`.
- **Block tooltips** are not under `HUD`: `_PERSISTENT/BLOCKS/Tooltips (runtime)/BlockTooltip - <block>`
  (the block's display name, not its button's name: "Small Wooden Block" for `SingleWood`). Some
  (the small fuel barrel's) lay their stats out past the box's edge in the plain game too.
- **The skin picker** (`SkinUIHolder`): its `OverlayButton` collider over the selected block is what
  a second click on the block hits to open it; keep it clickable whatever else of it is hidden.
  One that has faded out stays active with see-through materials (`VrPanes.Transparent`), and its
  skins keep live colliders: wherever it sits off its usual place, a closed picker is invisible
  buttons that take world clicks (`SelectSkinButton.OnClicked` throws a NullReferenceException on
  each). Move a closed one's colliders away too, all but the tab.
- **Send a button's collider away backwards, not sideways.** To stop a bar taking clicks
  (a window drawn over it, say), its `BoxCollider.center` moved 100000 units up hid every
  button's icon (`IconPivot/Icon`): the bars showed bare tiles, toggling as the mouse crossed
  the window. Moved straight back along the HUD camera's ray to beyond its far plane, the
  collider stays at its screen point, takes no mouse events, and the icons stay.
- **A selected tool's red** is a `MaterialPropertyBlock` colour over a dark `sharedMaterial` on
  `<Tool>/BG` (which also holds the tool's collider): copy it with `GetPropertyBlock` to draw the
  same red elsewhere. A selected block's red (`<block>/BG`) and a selected category's black
  (`<tab>/BG`) are plain materials.
- **The block bar's pictures are opaque 3D models** (`IconPivot/Icon`, the HUD's layer) that reach
  well towards the camera from their button's depth; the interface's quads are transparent and
  depth-tested against them. A tip or panel brought about 3 world units nearer the orthographic
  HUD camera draws over them (0.8 was not enough); it stays in place on screen.
- **The settings fold-out opens by growing from a flat strip at the top of the screen**; a rule
  that hides "wide strips at the edge" as bar background catches its labels mid-animation and
  keeps them off. Decide such hiding afresh every frame, and never inside a fold-out. Closed, that
  strip is still drawn: a 2-pixel row of (5,5,12) along the screen's top, invisible over the sky,
  a dark line wherever the bar is drawn over something else. Hide a renderer only while it is
  such a hairline (4 px or less, on the edge).
- **Tooltips sit in sub-buttons too.** Set-on-ground and reset-rotation are small buttons inside
  the move and rotate tools, each with its own `Tooltip` child, which `Find("Tooltip")` on the
  tool misses; it then counts as part of the tool and widens the bar's measured rectangle.
- **Not everything named "Tooltip" is a tip.** The settings fold-out's tooltip switch is
  `GENERAL/MuteButton/ToolTips/TooltipButton`, a red button with a collider (its icon a sibling).
  Tips are drawn only: test for a collider before treating one as a tip.
- **A faded tip stays active.** `Tooltip : ClickBehaviour` sits on the button (`tooltipParent`
  the tip) and fades the tip through its renderers' alpha, the private float `percent` (0 hidden,
  1 shown); the tip object is never switched off. Read `percent` by reflection to tell a tip
  on show from one that has faded; `activeInHierarchy` says nothing. Block tips
  (`BlockTooltip - <block>`) the same.
- **A tip's `Tooltip` is not always on a parent.** On a button it usually is (the tip a child), but
  in fold-out panels the tips are the panel's own children and their buttons are siblings: the
  toggles panel's `fold out/Tooltip` (two, unnamed apart) belong to `Bounds Toggle (1)` (free build)
  and `Allow Intersection (1)`; the info panel's `COM/TooltipCOM` to `COM/BG`, symmetry's
  `SymmetryOptions/Pivot/Tooltip` to `Pivot/SetPivot`. `GetComponentsInParent<Tooltip>` from the
  tip finds none (or the outer button's, with another `tooltipParent`). Search each ancestor's
  subtree for the `Tooltip` whose `tooltipParent` is the tip, nearest first, and cache it.
- **Some tips overflow their bubble.** Symmetry's "SET PIVOT" puts its two lines of description
  below its dark card; on a monitor they sit over the dark bar, cut out or raised over anything
  bright they are hard to read. Compare the `TextMesh` renderers' bounds with the `...BG` ones.

## The game's own window dragging

Besiege drags its windows with several behaviours, none of them shared: `UIDrag` (a
`ClickBehaviour`; `UIDragExt` derives from it) and `DragWindow` on mesh windows such as the
level editor's header, `DragableUI`, `DragableUIAlternative` and `PanelDragBehavior` (uGUI
`IDragHandler`s) on canvas windows. A mod that places windows itself (Besiege VR crops each
window by its rectangle) has to switch all of them off, or a drag by a header moves the window
out from under it. `enabled = false` is enough: `ClickBehaviour.OnCursorOver`, which every
`OnMouseOver` goes through, returns at once on a disabled behaviour, and uGUI sends no drag
to a disabled handler. They are game types, so `Object.FindObjectsOfType<UIDrag>()` finds them
directly; turn them back on when done.

`MouseOrbit.WASD` moves the orbit point along the camera rotator's `forward` and `right`, pitch
included (with `useNewCalculation`), in `wasdPosOffset` local to the offset's parent. To move a
viewer level, where they face, keep your own offset rather than feeding keys.

## Where the mouse is read, for a mod outside the loader

These notes are about loader mods. A mod that goes around the loader (01, *Going around
the mod loader*: doorstop and Cecil, since Harmony does not run on this Mono) can answer
the mouse itself instead of moving the real one. A few facts decide how:

- `Input.get_mousePosition` is managed: a wrapper over `INTERNAL_get_mousePosition`.
  Rewrite its **call sites** with Cecil before the assemblies load: `call
  Input::get_mousePosition` becomes `call YourInput::get_mousePosition`. Done and seen
  working: 29 sites in Assembly-CSharp, 1 in UnityEngine's `SendMouseEvents`, which then
  read through the replacement once a frame. A rewritten call site cannot be lost to
  inlining, which a patch on the short getter could be.
- Besiege reads it in 31 places directly and in 66 more through
  `InputManager.CursorPosition`. `Camera.ScreenPointToRay` has 36 call sites.
- Unity's own readers in 5.4 are managed too, so they can be patched:
  - `SendMouseEvents.DoSendMouseEvents`, the legacy `OnMouse*` dispatch, including its
    `targetTexture` skip above;
  - `PointerInputModule.GetMousePointerEventData`;
  - `StandaloneInputModule.UpdateModule` / `ActivateModule`.
- uGUI 5.4 has no `BaseInput` (added in later Unity), so there is no supported
  override; it has to be patched.
- The Linux player renders on a separate thread (`GfxDevice: creating device client;
  threaded=1` in Player.log). A native plugin's GL work has to go through
  `GL.IssuePluginEvent`, not a direct call from a script.

Found with `./tools/peek.sh calls get_mousePosition` (add
`-- <Managed>/UnityEngine.dll -- <Managed>/UnityEngine.UI.dll` for Unity's own).

## Reading a render back: ARGB32, and no depth shader

`Texture2D.ReadPixels` in 5.4 takes only ARGB32, RGB24, RGBAFloat or RGBAHalf textures. Into an
RGBA32 one it logs "Unsupported texture format for ReadPixels" and leaves the texture as made: every
pixel (0.804, 0.804, 0.804, 0.804), which reads as a real colour. `GetPixel` afterwards needs no
`Apply`.

The player ships no `Hidden/Internal-DepthNormalsTexture` (`Shader.Find` gives null), and no shader
can be built at run time, so a mod cannot read depth. To learn whether anything stands between the
camera and a surface, render with the far plane on that surface instead: a small off-axis camera
through the surface's corners, `RenderWithShader(Shader.Find("Unlit/Color"), "RenderType")` over a
clear of alpha 0, and every pixel with alpha is something in front. Fog off for it. That replacement
still drew additive `Particles/Additive` meshes (transparent by their tag), so switch off your own
see-through geometry for the render; materials whose `_Color` alpha is under the threshold are missed.
Besiege VR used this to hide floating title texts behind planets and islands, one 32 × 32 render a
frame, and took it out again: in the headset it did not work well enough to keep.

## The skin picker, and a block icon's skin

The block bar's skin picker (`SkinUIHolder`: `OverlayButton`, then `SkinSelectorUI` with a
`PrefabVisualUI`) stays active when closed and only fades out. Whether it is open is its public
`PrefabVisualUI.collapsed`; read that rather than measuring what it draws, which goes wrong the moment
anything else hides renderers for a render. It closes itself in `LateUpdate` on any left click while
none of its `UIHoverArea`s has the mouse (`MouseOver()`, set by OnMouseEnter/Exit) — so a moved panel
whose colliders did not move with it closes on the click meant for a skin. Each skin is a
`SelectSkinButton` (a `ClickBehaviour`, clicked on the press) whose `OnClicked` sets
`ReferenceMaster.ActiveSkin`; skins "2" and "3" of the official set are empty slots.

The bar's own icon follows the skin: `BlockButtonControl.SetMesh` swaps `myMeshFilter`'s mesh and
`SetMaterialFromSkin` puts the skin's texture in a **MaterialPropertyBlock**, not the material. A copy
of the icon's mesh and `sharedMaterials` shows the default skin; copy the property block too
(`GetPropertyBlock` / `SetPropertyBlock`), and copy again when the mesh or the block's `_MainTex`
changes.

## Checked

Besiege 5.4.0f3, Linux, September 2026 (drawing into a render texture after
`WaitForEndOfFrame`, and the sleep cost, December 2026). The `WaitForEndOfFrame` failure, the
`OnPostRender` compositor, the title-screen inventory, the nested panel, the focus pause
and the polling rate are measured; `Camera.Render` image correctness in levels and mouse
hit-testing in the nested view are not yet.
