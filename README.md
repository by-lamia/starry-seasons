# Starry Seasons

A Van Gogh style landscape that paints itself in Python, through a whole year:
summer wheat, autumn furrows, winter snow, and a starry night.

Everything you see is made by code. There are no images, textures or drawing
apps behind it. Every frame is about 32,000 brush strokes, and each one is
placed, coloured and turned by the program.

![Starry Seasons preview](assets/preview.gif)

Watch the full year, with the code running beside it:


https://github.com/user-attachments/assets/8cbeb209-5637-4767-ad42-e9f9e527ee93





## Why I made this

I love painting in my free time, and one of my favourite artists is Vincent van
Gogh. I really love *The Starry Night*, but I never dared to sketch it on paper,
because I knew I would ruin it.

One day I tried to draw at least the sky. While I was looking closely at it, I
realised that his brush strokes look a lot like pixels: small, separate marks
that together make a picture that feels like it is moving. That is when the idea
came to me. What if I made it with code instead?

I am not very good at coding, but I still wanted to make it happen. This project
is the result.

## How I think about the code

### 1. First, a map of the scene
The program starts by drawing the landscape as a plain map: sky, hills, orchard,
field, road, houses, windows, a tall cypress, small cypresses by the village
and olive trees in the field. At this point each pixel only
knows *what it is*, not what colour it is.

### 2. A palette for every season
Every part of the scene has four paints for every season: a base colour, a
light one, a dark one and an accent. I picked colours close to Van Gogh's:
cobalt and ultramarine blue, chrome yellow, orange, and deep green. To change
the season, the program slowly blends one set of paints into the next, so summer
melts into autumn instead of switching all at once.

### 3. Brush strokes that follow a direction
A brush stroke is just a short line with round ends. What makes it look like Van
Gogh is the *direction* of the strokes, so every part of the scene has its own
rule:

| Part of the painting | How the strokes move |
|---|---|
| Sky | Wind in bands, plus big swirls |
| Sun, moon, stars | Rings of light that slowly turn |
| Cypress trees | Long curved strokes swirling in clumps, rising into curling flame tips |
| Olive trees | Strokes curling round their crowns, on twisted trunks |
| Field in summer | Standing wheat that sways in the wind |
| Field in autumn and winter | Ploughed lines running toward the village |
| Road | Along the curve of the road, with wheel tracks and grassy edges |
| Houses | Straight walls, sloped roofs, dark blue outlines |

### 4. A sky that moves
The sky strokes are not fixed in place. In every frame, each one moves a little
along the wind and around the swirls, which is why the sky looks alive, just
like in *The Starry Night*.

### 5. Structure, not noise
In my first version the strokes were placed randomly, and the field looked
messy. Real paintings have order, so now the field is painted in rows: bright
on top, shadowed underneath, warm and cool in turn. Strokes that are closer to
you are bigger and are painted last, which gives the field depth.

### 6. Every season has its own life
- **Summer:** golden wheat, red poppies, crows flying across the sky
- **Autumn:** orange ploughed fields and falling leaves
- **Winter:** a lilac evening sky, falling snow, sparkling snow on the ground, smoke from the chimneys, and lit windows
- **Starry night:** a crescent moon, glowing stars and fireflies over the field

### 7. Finishing touches
A little shading makes the paint look thick, there is a faint canvas texture,
and bright things like the stars, the moon and the windows softly glow.

### 8. The code is part of the art
Next to the painting, the program shows its own code in an editor. It scrolls
to the part that is drawing the season you are watching.

## How to run it on your computer

You need **Python 3.9 or newer**. If you don't have it, download it from
[python.org](https://www.python.org/downloads/). On Windows, tick
**"Add Python to PATH"** during the install.

**1. Download the project**

Click the green **Code** button at the top of this page, then **Download ZIP**,
and unzip it. Or, if you use Git:

```bash
git clone https://github.com/by-lamia/starry-seasons.git
cd starry-seasons
```

**2. Open a terminal in the project folder**

- **Windows:** open the folder, click the address bar, type `cmd` and press Enter
- **Mac:** right click the folder and choose **New Terminal at Folder**
- **Linux:** right click inside the folder and choose **Open in Terminal**

**3. Install the three libraries it needs**

```bash
pip install -r requirements.txt
```

(On Mac or Linux, use `pip3` if `pip` doesn't work.)

**4. Run it**

```bash
python starry_seasons_by_lamia.py
```

(On Mac or Linux, use `python3`.)

A window opens and the painting starts. Press **Q** or **Esc** to close it.

The live window is slow, a few frames per second, because the computer paints
32,000 strokes for every frame. To see it smooth, save it as a video instead:

```bash
python starry_seasons_by_lamia.py --out my_year.mp4
```

This takes about 2 to 4 minutes, then you can play `my_year.mp4` in any video
player. If you have [FFmpeg](https://ffmpeg.org/download.html) installed, the
video will be smaller and will play everywhere, but it is not required.

**Other options**

```bash
python starry_seasons_by_lamia.py --still 23              # save one picture at 23 seconds
python starry_seasons_by_lamia.py --out short.mp4 --seconds 10   # a shorter video
```

## Make it your own

Open `starry_seasons_by_lamia.py` and try changing:

- `PAINT`: the colours of every part of the painting, in every season
- `YEAR_SECONDS`: how many seconds one full year takes
- `SWIRLS`: where the sky swirls, how big they are and how strongly they turn
- `build_scene()`: move the cypress, the road or the village

## Built with

Python, NumPy, OpenCV and Pillow.
