# Math, vectors and seeds

> Status: **Implemented**: the Math pack's vector, integer and by-data-type nodes, Mix and the colour nodes, the Logic pack's Compare (with its String type), and the Input pack's Seed. How a node is written is [graph/nodes/README.md](../graph/nodes/README.md), and every pack is listed in [packs.md](packs.md).

## Vectors

Vector 2D, 3D and 4D (`vector2`, `vector3`, `vector4`) are lists of 2, 3 or 4 numbers: x, y, z and w. They're like Blender's vector sockets of each dimension: one colour, and a widget with a number field for each component under the input's name.

A node that works in any dimension has a **Dimensions** property (2D, 3D, 4D; `common.DIMENSIONS`). It sets its vector sockets' type, and hides what that dimension doesn't have.

**Links convert** as Blender's do:

- **A number** fills every component.
- **A vector into a number** is its components' mean. Into a boolean, it's whether any component isn't 0.
- **Between dimensions,** a vector is cut, or filled with zeros.
- **A colour** is its red, green and blue from 0 to 1 (and alpha in 4D). A vector becomes a colour the same way, opaque without a w.
- **JSON** converts both ways: a list, or an object's `x`, `y`, `z` and `w`. Text is the list as JSON.

A value of the wrong length from a widget or a model is cut or filled the same way. A model gives a vector as a list of its numbers.

The nodes:

- **Vector** (Input): a vector to link anywhere.
- **Combine XYZ** and **Separate XYZ**: a vector from its numbers and back, with Z for 3D and 4D and W for 4D.
- **Vector Math**: Blender's operations, number by number (Add, Divide, Power, Floor, Snap, Wrap, Sine…) or on whole vectors (Cross Product, Project, Reflect, Refract, Faceforward, Dot Product, Distance, Length, Scale, Normalize).
  - As in Math, an undefined result (a division by zero, normalizing a zero vector) is 0.
  - The cross product is 3D's. A 2D vector is taken with z = 0 and a 4D one without w, and the result is fitted back.

### Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Combine XYZ, Separate XYZ and Vector Math | 3D only | A Dimensions property, 2D, 3D or 4D, typing their vector sockets and hiding Z and W where there are none | One node for each job rather than one per dimension, as Map Range's Data Type does |
| Cross Product in 2D and 4D | Only 3D vectors | A 2D vector is taken with z = 0 and a 4D one without w, and the result fitted back | Gives the useful answer (a 2D cross product's z) rather than an error |

## Integers

**Integer Math** is Blender's, on whole numbers in and out. Its operations are Add, Subtract, Multiply, Divide, Multiply Add, Absolute, Negate, Power, Minimum, Maximum, Sign, Divide Round, Divide Floor, Divide Ceil, Floored Modulo, Truncated Modulo, Greatest Common Divisor and Least Common Multiple.

- **Divide** drops the remainder toward zero, as Blender's does. **Divide Round** rounds halves away from zero.
- **Truncated Modulo** has the sign of the first value, and **Floored Modulo** that of the second.
- **Zero.** As in Math, a division by zero is 0. So is a negative power of anything but 1 and −1.
- **Sockets.** The second Value is hidden for Absolute, Negate and Sign. The third is shown only for Multiply Add.

A result past 2⁵³, more than JavaScript holds exactly, is shown as text in the editor, as every run's results are.

### Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Integer size | 32-bit, wrapping around on overflow | As big as they need to be; Power stops at the largest (or smallest) 64-bit integer | Python's integers don't overflow, and wrapping would give a wrong answer silently; the cap keeps a huge power from taking the engine's time and memory |

## Map Range and Random Value

Math, Clamp, Vector Math, Combine XYZ, Separate XYZ, Integer Math, Map Range and Random Value also take a [field](../graph/fields.md#nodes-that-take-a-field), and give one when one comes in, as Compare, Boolean Math and Switch do.

Map Range and Random Value have a **Data Type** property, as Blender's do: Float, Integer, or Vector 2D, 3D or 4D; Random Value has Boolean too. It sets the type of their value sockets. A vector is worked number by number.

- **Map Range** maps Value from From Min–From Max to To Min–To Max. Its Interpolation is Blender's:
  - **Linear** maps in proportion;
  - **Stepped Linear** maps in Steps equal steps (Blender's `floor(t × (steps + 1)) / steps`, so Steps 0 gives To Min);
  - **Smooth Step** and **Smoother Step** ease in and out.

  Clamp keeps the result between To Min and To Max. It's hidden for the smooth steps, which never leave that range. A From Min equal to From Max gives To Min. An integer is mapped as a float and rounded, halves away from zero.
- **Random Value** gives a value between Min and Max, the same for the same Seed.
  - An integer can be Min, Max or anything between.
  - Each number of a vector is picked between Min's and Max's.
  - A boolean is true as often as Probability says, from 0 (never) to 1 (always). Min and Max are hidden for it.
  - A Float is the same number for a seed as it was before Random Value had a Data Type, so older workflows keep their values.
  - Its **ID**, empty unless linked, gives each element of a field its own value; where it's empty, by the element's ID. Given one value, it changes the result as a seed does.

### Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Map Range's data types | Float and Vector | Float, Integer, and Vector 2D, 3D and 4D | Integers come up often in workflows (counts, indexes), and rounding inside the node saves a conversion after it; every vector size works, as everywhere in JIG |
| Random Value without fields | Always a field, by its ID | One value unless something given to it is a field ([fields](../graph/fields.md#nodes-that-take-a-field)) | Random Value gives numbers everywhere in JIG, not only on geometry |

## Compare

**Compare** (Logic) gives true when A is less than, greater than, equal to… B, as Blender's does. Its **Data Type** property is Float (two numbers) or String (two texts). Each type has its own A and B, so switching keeps each pair's values and links, as Blender's pairs of sockets do. A Compare saved before it had a Data Type is Float.

- **Float** offers every Operation: Less Than, Less Than or Equal, Greater Than, Greater Than or Equal, Equal and Not Equal. It works on a [field](../graph/fields.md#nodes-that-take-a-field) too. A value that still isn't a number once made its socket's type (text such as `abc`, given it by a tool call, say), fails the node, naming the input: "Compare's A isn't a number: 'abc'". Two such texts are never compared as text.
- **String** offers only Equal and Not Equal, as Blender's does ([options a menu offers](../graph/nodes/menus-and-panels.md#options-a-menu-offers)).
  - Texts are compared letter for letter, as Blender's are. Capitals and spaces count, so "Weekly" isn't "weekly" or "Weekly ".
  - An Operation String doesn't offer, set before String was picked or linked from a menu, counts as Equal, as Blender sets Equal when String is picked.

A dashboard's wiring has the same node, worked out by the editor's twin as values change ([dashboard/wiring.md](../editors/dashboard/wiring.md#logic-in-the-wiring)). So a Select's value in one placement shows or hides another.

### Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Compare's data types | Float, Integer, Vector, String and Colour | Float and String | Numbers and texts are what workflows and dashboards compare; the others can follow as they're needed |
| An operation String doesn't offer | Set to Equal when String is picked | Kept, and taken as Equal | Operation is a socket, which can be linked; the widget shows Equal, so what's shown is what's done |

## Mix and colours

These are Blender's Mix and its colour nodes (`nodes/math/colour.py`). They work on values, [fields](../graph/fields.md#nodes-that-take-a-field) and [materials' shader values](materials.md#merged-with-jigs-nodes) alike.

Each node describes its work once, as MaterialX's nodes (`fields/colour_ops.py`). Given a field or a shader value, it gives that description. Given values, it gives the description worked out once. So a colour mixed on a value, on a geometry and in a material is the same.

Colours are worked in linear light, as Blender's are, with A's alpha kept. A Colour widget's sRGB is made linear on the way in, and back on the way out.

- **Mix** (Utilities › Math) mixes A and B by Factor: A at 0 and B at 1. Its **Data Type** is one of:
  - Float;
  - Vector;
  - Vector (Non-Uniform), with a Factor for each component;
  - Colour, which has Blender's **Blending Mode**: Mix, Darken, Multiply, Colour Burn, Lighten, Screen, Colour Dodge, Add, Overlay, Soft Light, Linear Light, Difference, Exclusion, Subtract, Divide, Hue, Saturation, Colour and Value, with their formulas.

  Clamp Factor keeps Factor from 0 to 1. Clamp Result does the same for a colour.
- **Utilities › Colour:**
  - **Brightness/Contrast**;
  - **Hue/Saturation/Value**, by Factor: Hue 0.5 is no change, and Saturation and Value multiply;
  - **Invert Colour**, by Factor;
  - **Combine Colour** and **Separate Colour**, by **Mode** RGB, HSV or HSL, with Alpha.

  The Image menu's nodes of the same names are the compositor's, on images.

### Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Mix's Factor Mode | A property beside Data Type | A Data Type of its own, Vector (Non-Uniform) | A node's sockets are shown by one menu |
| Mix's and the colour nodes' menus | Properties in the header | Menu sockets, Blending Mode and Mode | As Math's Operation; they change no socket |
| A colour worked out on values | Any value, above 1 too | Kept between 0 and 1 | A Colour socket's value is an sRGB colour from 0 to 1; on a field or in a material it isn't |

## Seed

**Seed** (Input › Seed) gives a seed to link into the nodes that take one: Random Value, or a model's (Chat's). Its **Each Run** says what the seed does before each run, as ComfyUI's "control after generate" does after one:

| Each Run | Before a run |
|---|---|
| Fixed | Stays as it is, so a cached result is reused ([execution/caching-and-live-runs.md](../graph/execution/caching-and-live-runs.md#caching)) |
| Increment | Goes up by 1 |
| Decrement | Goes down by 1, and stops at 0 |
| Random | Becomes a new random one, from 0 to 4,294,967,295 (32 bits, what models take) |

- **Before the run, not after.** The node shows the seed the last run used. So a result you like can be kept by switching to Fixed, and its seed is the one shown.
- **In the node editor,** every run (Run, Run Fresh, Run to Here, a viewer run) moves the seeds of the Seed nodes it uses, and writes them back to their nodes.
  - This is an undo step of its own, **Move Seeds**, apart from the edits before the run. The workflow has unsaved changes, and Ctrl+Z gives the old seeds back.
  - The engine moves them (`move_seeds` in `POST /api/run`, [architecture/api.md](../architecture/api.md)), and the run uses the new values.
  - A node the run doesn't use isn't moved. One in a group moves once, however many instances of the group run.
  - Runs queued together by the header's **Runs** count each move the seed from the one before, and the node shows the last ([execution/run-queue.md](../graph/execution/run-queue.md)).
- **Elsewhere** (automations, tasks, agents, dashboards and Run Workflow), a run never changes the workflow. So Fixed, Increment and Decrement give the seed as saved, and Random gives a new one each run that's never written anywhere.
- **What can't be written back** is run as it would be elsewhere: a Seed with Each Run or Seed linked (Each Run is known only once the run reaches it), one inside a linked group, and every Seed of a locked workflow.
- **Not cached.** Random gives a new seed even in a run that reuses results, and the nodes after it are keyed on the seed it gives.

### Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| A seed that moves | Each random node has a Seed input, animated with the frame (`#frame`) for a new value per frame | A Seed node whose Each Run moves it before each run, as ComfyUI's Seed widgets do after each | JIG has runs rather than frames; before rather than after, so the node shows the seed of the result in front of you |

## Open questions

- None for now.
