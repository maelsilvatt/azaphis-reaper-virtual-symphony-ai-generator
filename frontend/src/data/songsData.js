import coverMidnightDrive from '../assets/covers/midnight-drive.jpg';
import coverOceanBreeze from '../assets/covers/ocean-breeze.jpg';
import coverEchoesOfYou from '../assets/covers/echoes-of-you.jpg';
import coverGoldenHour from '../assets/covers/golden-hour.jpg';

import videoMidnightDrive from '../assets/videos/midnight-drive.mp4';
import videoOceanBreeze from '../assets/videos/ocean-breeze.mp4';
import videoEchoesOfYou from '../assets/videos/echoes-of-you.mp4';
import videoGoldenHour from '../assets/videos/golden-hour.mp4';

/**
 * @typedef {Object} Song
 * @property {string} id - Unique identifier used for routing, deep linking, and state management.
 * @property {string} title - The display name of the track.
 * @property {string} artist - The performer or composer.
 * @property {string} key - The original musical key (e.g., 'Am', 'G').
 * @property {string} genre - The musical classification.
 * @property {string} coverUrl - Resolved bundler path to the cover image asset.
 * @property {string} videoUrl - Resolved bundler path to the background video asset.
 * @property {string} audioUrl - External URL pointing to the audio stream.
 * @property {string} chordsText - Pre-formatted raw string containing the structural chords and lyrics.
 */

/**
 * Serves as an in-memory mock database for the application's catalog state.
 * @type {Song[]}
 */
export const songsData = [
  {
    id: "midnight-drive",
    title: "Midnight Drive",
    artist: "Nightowl",
    key: "Am",
    genre: "Acoustic Rock",
    coverUrl: coverMidnightDrive,
    videoUrl: videoMidnightDrive,
    audioUrl: "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3",
    chordsText: `[Intro]
Am  C  G  D
Am  C  G  D

[Verse 1]
Am          C             G          D
Cruising down the highway under neon lights
Am          C             G          D
Shadows of the city fading out of sight
Am          C             G          D
Got the radio playing our favorite song

[Verse 2]
Am          C             G          D
The clock is ticking but we don't care at all
Am          C             G          D
Just two wild hearts answering the night's call
Am          C             G          D
Leaving the world and all our fears behind

[Chorus]
C           G             Am          F
This is a midnight drive into the unknown
C           G             Am          F
We don't need a map, we are not alone
C           G             F
Just hold on tight to me

[Bridge]
F                         G
No looking back, the road is open wide
Am                        C
With you right here sitting by my side
F                         G
We'll chase the dawn until the stars collide

[Chorus]
C           G             Am          F
This is a midnight drive into the unknown
C           G             Am          F
We don't need a map, we are not alone
C           G             F
Just hold on tight to me

[Outro]
Am  C  G  D
Am  C  G  Am`
  },
  {
    id: "ocean-breeze",
    title: "Ocean Breeze",
    artist: "The Waves",
    key: "G",
    genre: "Pop",
    coverUrl: coverOceanBreeze,
    videoUrl: videoOceanBreeze,
    audioUrl: "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-2.mp3",
    chordsText: `[Intro]
G  Em  C  D

[Verse 1]
G           Em            C          D
Sunlight kissing the sand on a summer day
G           Em            C          D
Watching all the worries drift so far away

[Verse 2]
G           Em            C          D
Footprints in the water fading with the tide
G           Em            C          D
There is no other place that I would rather hide

[Chorus]
C           D             G          Em
Feel the ocean breeze blowing through your hair
C           D             G          Em
Like we don't have a single care
C           D             G
Yeah, we are free today

[Bridge]
C                         D
Let the music play and dance into the night
G                         Em
Everything's gonna be alright
C                         D
Underneath the stars so bright

[Chorus]
C           D             G          Em
Feel the ocean breeze blowing through your hair
C           D             G          Em
Like we don't have a single care
C           D             G
Yeah, we are free today

[Outro]
G  Em  C  D
G  Em  G`
  },
  {
    id: "echoes-of-you",
    title: "Echoes of You",
    artist: "Lumina",
    key: "C",
    genre: "Indie",
    coverUrl: coverEchoesOfYou,
    videoUrl: videoEchoesOfYou,
    audioUrl: "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-3.mp3",
    chordsText: `[Intro]
C  F  Am  G

[Verse 1]
C           F             Am          G
Empty rooms and crowded thoughts tonight
C           F             Am          G
Looking for your ghost in the candlelight

[Verse 2]
C           F             Am          G
The clock is ticking slow on the mantelpiece
C           F             Am          G
Trying to find a way to get some peace

[Chorus]
F           G             C          Am
Every whisper in the dark sounds like your name
F           G             C          Am
The echoes of you remain the same
F           G             C
And I can't let you go

[Bridge]
F                         G
Maybe time will heal the space between
Am                        C
The broken pieces of a beautiful dream
F                         G
But right now you are all I see

[Chorus]
F           G             C          Am
Every whisper in the dark sounds like your name
F           G             C          Am
The echoes of you remain the same
F           G             C
And I can't let you go

[Outro]
C  F  Am  G
C  F  C`
  },
  {
    id: "golden-hour",
    title: "Golden Hour",
    artist: "Solar Flare",
    key: "D",
    genre: "Rock",
    coverUrl: coverGoldenHour,
    videoUrl: videoGoldenHour,
    audioUrl: "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-4.mp3",
    chordsText: `[Intro]
D  A  Bm  G
D  A  Bm  G

[Verse 1]
D           A             Bm          G
The sky is turning orange, melting into gold
D           A             Bm          G
The greatest story that was ever told

[Verse 2]
D           A             Bm          G
The shadows lengthen as the sun goes down
D           A             Bm          G
We are the kings and queens of this town

[Chorus]
G           A             D          Bm
We are shining bright in the golden hour
G           A             D          Bm
We hold the magic and the power
G           A             D
Nothing can stop us now

[Bridge]
G                         A
And when the darkness starts to fall
Bm                        D
We won't be afraid at all
G                         A
We stood together through it all

[Guitar Solo]
D  A  Bm  G
D  A  Bm  G

[Chorus]
G           A             D          Bm
We are shining bright in the golden hour
G           A             D          Bm
We hold the magic and the power
G           A             D
Nothing can stop us now

[Outro]
D  Bm  G  A
D  Bm  D`
  }
];