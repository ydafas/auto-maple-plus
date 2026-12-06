<h1 align="center">
  Auto Maple (Classic World)
</h1>

A fork of Auto Maple retargeted to **MapleStory Classic World** only. It plays the game
with simulated key presses and OpenCV template matching on the minimap.

**What changed from upstream Auto Maple:**

- **Classic World only.** Modern-only systems (runes, Cash Shop reset, EXP coupons,
  Especia/Polo portals and so on) are switched off in `src/common/classic.py`.
- **Templates are loaded per profile** from `assets/classic/`, falling back to the old
  ones. Capture the Classic versions before relying on the bot; see
  [`assets/classic/README.md`](assets/classic/README.md).
- **No code is downloaded at start-up.** The `resources` folder (command books,
  routines, layouts) is part of this repo instead of a git submodule that was reset from
  GitHub on every launch.
- **Login secrets are stored in Windows Credential Manager**, not in plain text under
  `.settings/`. Old plain-text values are moved automatically on first start.
- **The Interception driver is optional.** Key presses use it when installed and fall
  back to standard Windows input otherwise (`src/common/vkeys.py`).
- **Explore mode**: learn a map by walking it once (F8), then press F4 and the bot
  recognizes the map, patrols its platforms and attacks monsters it sees moving.
- **Skills & Potions tab**: edit skills, keys, buff durations and auto-potion rules per
  character profile, no code changes needed. The default profile is a Classic Magician.
- **Offline tests** (`python -m pytest`) and tools to check templates against saved
  screenshots (`tools/`).

Automating play breaks Nexon's terms of service and can get accounts banned.

<br>


<h2 align="center">
  Minimap
</h2>

<table align="center" border="0">
  <tr>
    <td>
Auto Maple uses <b>OpenCV template matching</b> to determine the bounds of the minimap as well as the various elements within it, allowing it to accurately track the player's in-game position. If <code>record_layout</code> is set to <code>True</code>, Auto Maple will record the player's previous positions in a <b>quadtree-based</b> Layout object, which is periodically saved to a file in the "layouts" directory. Every time a new routine is loaded, its corresponding layout file, if it exists, will also be loaded. This Layout object uses the <b>A* search algorithm</b> on its stored points to calculate the shortest path from the player to any target location, which can dramatically improve the accuracy and speed at which routines are executed.
    </td>
    <td align="center" width="400px">
      <img align="center" src="https://user-images.githubusercontent.com/69165598/123177212-b16f0700-d439-11eb-8a21-8b414273f1e1.gif"/>
    </td>
  </tr>
</table>

<br>








<h2 align="center">
  Command Books
</h2>

<p align="center">
  <img src="https://user-images.githubusercontent.com/69165598/123372905-502e5d00-d539-11eb-81c2-46b8bbf929cc.gif" width="100%"/>
  <br>
  <sub>
    The above video shows Auto Maple consistently performing a mechanically advanced ability combination.
  </sub>
</p>
  
<table align="center" border="0">
  <tr>
    <td width="100%">
Designed with modularity in mind, Auto Maple can operate any character in the game as long as it is provided with a list of in-game actions, or a "command book". A command book is a Python file that contains multiple classes, one for each in-game ability, that tells the program what keys it should press and when to press them. Once a command book is imported, its classes are automatically compiled into a dictionary that Auto Maple can then use to interpret commands within routines. Commands have access to all of Auto Maple's global variables, which can allow them to actively change their behavior based on the player's position and the state of the game.
    </td>
  </tr>
</table>
  
<br>







<h2 align="center">
  Routines
</h2>

<table align="center" border="0">
  <tr>
    <td width="350px">
      <p align="center">
        <img src="https://user-images.githubusercontent.com/69165598/150469699-d8a94ab4-7d70-49c3-8736-a9018996f39a.png"/>
        <br>
        <sub>
          Click <a href="https://github.com/tanjeffreyz02/auto-maple/blob/f13d87c98e9344e0a4fa5c6f85ffb7e66860afc0/routines/dcup2.csv">here</a> to view the entire routine.
        </sub>
      </p>
    </td>
    <td>
A routine is a user-created CSV file that tells Auto Maple where to move and what commands to use at each location. A custom compiler within Auto Maple parses through the selected routine and converts it into a list of <code>Component</code> objects that can then be executed by the program. An error message is printed for every line that contains invalid parameters, and those lines are ignored during the conversion. 
<br><br>
Below is a summary of the most commonly used routine components:
<ul>
  <li>
    <b><code>Point</code></b> stores the commands directly below it and will execute them in that order once the character is within <code>move_tolerance</code> of the specified location. There are also a couple optional keyword arguments:
    <ul>
      <li>
        <code>adjust</code> fine-tunes the character's position to be within <code>adjust_tolerance</code> of the target location before executing any commands.
      </li>
      <li>
        <code>frequency</code> tells the Point how often to execute. If set to N, this Point will execute once every N iterations.
      </li>
      <li>
        <code>skip</code> tells the Point whether to run on the first iteration or not. If set to True and frequency is N, this Point will execute on the N-1th iteration.
      </li>
    </ul>
  </li>
  <li>
    <b><code>Label</code></b> acts as a reference point that can help organize the routine into sections as well as create loops.
  </li>
  <li>
    <b><code>Jump</code></b> jumps to the given label from anywhere in the routine.
  </li>
  <li>
    <b><code>Setting</code></b> updates the specified setting to the given value. It can be placed anywhere in the routine, so different parts of the same routine can have different settings. All editable settings can be found at the bottom of <a href="https://github.com/tanjeffreyz02/auto-maple/blob/v2/settings.py">settings.py</a>.
  </li>
</ul>
    </td>
  </tr>
</table>

<br>








<h2 align="center">
  Runes
</h2>

<p align="center">
  <img src="https://user-images.githubusercontent.com/69165598/123479558-f61fad00-d5b5-11eb-914c-8f002a96dd62.gif" width="100%"/>
</p>

<table align="center" border="0">
  <tr>
    <td width="100%">
<i>Runes were added to MapleStory years after the Big Bang update, so this feature is off for Classic World unless you confirm runes exist there (see <code>src/common/classic.py</code>).</i> Upstream Auto Maple has the ability to automatically solve "runes", or in-game arrow key puzzles. It first uses OpenCV's color filtration and <b>Canny edge detection</b> algorithms to isolate the arrow keys and reduce as much background noise as possible. Then, it runs multiple inferences on the preprocessed frames using a custom-trained <b>TensorFlow</b> model until two inferences agree. Because of this preprocessing, Auto Maple is extremely accurate at solving runes in all kinds of (often colorful and chaotic) environments.
    </td>
  </tr>
</table>


<br>









<h2 align="center">
  Video Demonstration
</h2>

<p align="center">
  <a href="https://www.youtube.com/watch?v=qs8Nw55edhg"><b>Click below to watch the full video</b></a>
</p>

<p align="center">
  <a href="https://www.youtube.com/watch?v=qs8Nw55edhg">
    <img src="https://user-images.githubusercontent.com/69165598/123308656-c5b61100-d4d8-11eb-99ac-c465665474b5.gif" width="600px"/>
  </a>
</p>

<br>



<h2 align="center">
  Setup
</h2>

<ol>
  <li>
    Install <a href="https://www.python.org/downloads/">Python</a> 3.11 to 3.14 (64-bit). Tick "Add python.exe to PATH".
  </li>
  <li>
    In this folder, open a command prompt and run:
    <pre><code>python -m pip install -r requirements.txt</code></pre>
  </li>
  <li>
    Capture the Classic World templates listed in <code>assets/classic/README.md</code>,
    then check them with:
    <pre><code>python tools/check_templates.py</code></pre>
  </li>
  <li>
    Optional: install the <a href="https://github.com/oblitum/Interception">Interception driver</a>
    (needs admin and a reboot). Without it, the bot uses standard Windows input.
  </li>
  <li>
    Create a desktop shortcut:
    <pre><code>python setup.py</code></pre>
    Or start the bot directly with <code>python main.py</code>.
    The bot asks to restart as Administrator (one UAC prompt). Say yes: MapleStory runs
    elevated, and without admin rights Windows hides your F4/F5/F8 presses in the game
    from the bot and blocks the keys it sends.
  </li>
  <li>
    In the bot, load <code>resources/command_books/classic_profile.py</code> (File &gt; Load
    Command Book), then open the <b>Skills &amp; Potions</b> tab to set your skills, buff
    durations and potion rules.
  </li>
</ol>

<h2 align="center">
  Skills &amp; Potions
</h2>

Skills, keys, buff durations and potions live in a <b>profile</b> (<code>resources/profiles/*.json</code>),
edited in the <b>Skills &amp; Potions</b> tab. The default profile is a level ~20 Classic Magician
(Magic Claw, Energy Bolt, Magic Guard, Magic Armor, and Teleport for when you reach 2nd job).

<ul>
  <li><b>Attack</b> skills are used by the routine's <code>attack</code> command; the first enabled one is the default (<code>attack, left, repetitions=3</code> or <code>attack, right, skill=Energy Bolt</code>).</li>
  <li><b>Buff</b> skills are recast automatically a few seconds before their duration runs out.</li>
  <li><b>Move</b> skills (Teleport) replace jumping for movement when enabled.</li>
  <li><b>Other</b> skills run only when a routine calls them: <code>skill, Skill Name</code>.</li>
  <li><b>Potions</b>: set the potion key and the HP/MP percentage to drink below, then click <b>Pick</b> and drag a box around each bar on the game screen. <b>Read bars now</b> shows the current reading. Tick <b>Auto-potion</b> and click <b>Save</b>.</li>
</ul>

<h2 align="center">
  Explore mode
</h2>

Instead of writing a routine, the bot can learn a map once and then grind it by itself
(<b>Maps &amp; Explore</b> tab).

<ol>
  <li><b>Learn the map:</b> press <b>F8</b>, walk every platform you want it to use and take the
  ropes, jumps and drops between them, then press <b>F8</b> again. The map is recognized from its
  minimap and saved in <code>resources/maps/</code>. Learning again adds to it.</li>
  <li><b>Explore:</b> tick <b>Explore mode</b>, click <b>Save settings</b>, then press <b>F4</b> on a
  learned map. The bot keeps its buffs up, scans for monsters, attacks the nearest one in reach,
  otherwise patrols the platform, and every so often moves to another platform the way you did.</li>
</ol>

Monsters are found by motion: the bot stands still for a moment, compares two screenshots and
treats anything moving near your character as a target. It finds your character from your name
tag; if you play another character, click <b>Capture my name tag</b> and drag a box around the
name. <b>Test monster scan</b> shows what it sees right now. On a map it hasn't learned, the bot
holds position and fights whatever comes into reach.

<h2 align="center">
  Tests
</h2>

<pre><code>python -m pip install pytest
python -m pytest</code></pre>

The tests run without the game. Add full-window Classic screenshots to
<code>assets/classic/screenshots/</code> to also test detection on real frames.
