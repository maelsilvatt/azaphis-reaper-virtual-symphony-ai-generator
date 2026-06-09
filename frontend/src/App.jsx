import React, { useState, useRef, useEffect } from 'react';
import {
  Search, Guitar, Mic, Music, TrendingUp, Star,
  Play, Pause, Settings, ArrowLeftRight, ScrollText,
  ArrowLeft, Users, MessageSquareText, BookOpenText,
  ChevronRight, Compass, ArrowRight, Video
} from 'lucide-react';

// Assuming songsData is provided locally in the project structure
import { songsData } from './data/songsData';

// --- Pure Helper Functions ---

/**
 * Converts a standard string into a URL-friendly slug.
 * Ensures consistent matching between URL parameters and application data.
 */
const createSlug = (text) => text.toLowerCase().replace(/\s+/g, '-');

/**
 * Maps semantic difficulty levels to specific UI badge colors.
 */
const getDifficultyBadgeColor = (level = "Medium") => {
  const normalizedLevel = level.toLowerCase();
  if (["easy", "fácil"].includes(normalizedLevel)) return "bg-emerald-600 text-white";
  if (["hard", "difícil"].includes(normalizedLevel)) return "bg-red-600 text-white";
  return "bg-amber-600 text-white";
};

// --- Sub-Components ---

const Sidebar = ({ selectedSong, isPlaying, onTogglePlay }) => (
  <aside className="w-66 bg-white border-r border-slate-200 flex flex-col justify-between p-5 z-10 shadow-[4px_0_24px_rgba(0,0,0,0.02)]">
    <div>
      <div className="flex items-center gap-1.5 mb-8 px-1">
        <span className="text-2xl font-black tracking-wider text-orange-500">STEIN</span>
        <span className="text-2xl font-light text-slate-400 tracking-wide">CHORDS</span>
      </div>

      <div className="mb-6 relative">
        <div className="relative flex items-center">
          <Search className="absolute left-3 text-slate-400 w-4 h-4" />
          <input
            type="text"
            placeholder="Search chords & artists..."
            className="w-full bg-slate-50 border border-slate-200 rounded-xl pl-10 pr-16 py-2.5 text-xs text-slate-700 placeholder-slate-400 focus:outline-none transition-all"
            disabled
          />
          <div className="absolute right-2 flex items-center gap-1.5 text-slate-400 bg-white border border-slate-100 rounded-md px-1.5 py-0.5 shadow-sm scale-90">
            <Guitar className="w-3.5 h-3.5" />
            <Mic className="w-3.5 h-3.5" />
          </div>
        </div>
        <p className="text-[10px] text-slate-400/80 mt-2 font-medium px-1">Search is server-side only (mocked)</p>
      </div>

      <nav className="space-y-1.5">
        <button className="w-full flex items-center gap-2.5 px-4 py-2.5 rounded-xl text-xs bg-orange-500 text-white font-bold shadow-md shadow-orange-500/20 hover:bg-orange-600 transition-colors">
          <Music className="w-4 h-4" /> Explore Catalog
        </button>
        <button className="w-full flex items-center gap-2.5 text-left px-4 py-2.5 rounded-xl text-xs font-semibold text-slate-500 hover:bg-slate-50 hover:text-orange-500 transition-colors cursor-not-allowed" disabled>
          <TrendingUp className="w-4 h-4" /> Top Charts
        </button>
        <button className="w-full flex items-center gap-2.5 text-left px-4 py-2.5 rounded-xl text-xs font-semibold text-slate-500 hover:bg-slate-50 hover:text-orange-500 transition-colors cursor-not-allowed" disabled>
          <Star className="w-4 h-4" /> My Playlists
        </button>
      </nav>
    </div>

    {selectedSong && (
      <div className="bg-white border border-slate-200 p-3 rounded-2xl shadow-sm flex items-center gap-3 mb-4">
        <div
          className="w-10 h-10 bg-cover bg-center rounded-xl flex-shrink-0 relative overflow-hidden"
          style={{ backgroundImage: `url(${selectedSong.coverUrl})` }}
        >
          <div className="absolute inset-0 bg-black/20 flex items-center justify-center text-white">
            <Video className="w-4 h-4 opacity-80" />
          </div>
        </div>
        <div className="overflow-hidden flex-1">
          <p className="font-bold text-xs text-slate-900 truncate">{selectedSong.title}</p>
          <div className="flex items-center gap-1.5">
            <button onClick={onTogglePlay} className="text-slate-600 hover:text-orange-500 transition-colors">
              {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            </button>
            <span className="text-[10px] text-slate-400 font-mono">Active Video</span>
          </div>
        </div>
      </div>
    )}

    <div className="border-t border-slate-100 pt-4 px-1">
      <p className="text-[10px] text-slate-400 font-medium">v1.0.1 (Production Build)</p>
    </div>
  </aside>
);

const TopNavigation = ({ selectedSong }) => (
  <header className="bg-slate-200/40 border-b border-slate-200/60 px-8 py-4 flex justify-between items-center shrink-0 backdrop-blur-sm z-10">
    <h1 className="text-base font-bold text-slate-800 tracking-tight">
      {selectedSong ? `${selectedSong.artist} — ${selectedSong.title}` : "Global Chord Database"}
    </h1>
    <div className="flex gap-2">
      <button className="px-3 py-1.5 bg-white border border-slate-200 hover:border-orange-300 hover:text-orange-500 transition-colors rounded-xl text-xs font-semibold text-slate-500 shadow-sm cursor-not-allowed flex items-center gap-1.5" disabled>
        <Settings className="w-3.5 h-3.5" /> Simplified
      </button>
      <button className="px-3 py-1.5 bg-white border border-slate-200 hover:border-orange-300 hover:text-orange-500 transition-colors rounded-xl text-xs font-semibold text-slate-500 shadow-sm cursor-not-allowed flex items-center gap-1.5" disabled>
        <ArrowLeftRight className="w-3.5 h-3.5" /> Transpose Key
      </button>
      <button className="px-3 py-1.5 bg-slate-300 text-slate-700 border border-slate-300 rounded-xl text-xs font-semibold shadow-sm cursor-not-allowed flex items-center gap-1.5" disabled>
        <ScrollText className="w-3.5 h-3.5" /> Auto-Scroll
      </button>
    </div>
  </header>
);

const CatalogGrid = ({ songs, onSelectSong }) => (
  <div className="max-w-6xl mx-auto w-full">
    <div className="bg-gradient-to-r from-orange-500 to-amber-500 rounded-3xl p-7 mb-8 shadow-md shadow-orange-500/10 text-white flex justify-between items-center">
      <div className="max-w-2xl">
        <h2 className="text-xl font-extrabold mb-1 tracking-tight">Welcome to the Stein Chords</h2>
        <p className="text-xs text-orange-50 opacity-90 leading-relaxed">
          Explore our vast library of accurate, responsive chords for every level. Sign in to save your progress and access premium features.
        </p>
      </div>
      <button className="flex items-center gap-2 bg-white text-slate-800 font-bold text-xs px-4 py-2 rounded-xl shadow-sm hover:bg-orange-50 transition-colors whitespace-nowrap">
        <svg className="w-4 h-4 shrink-0" viewBox="0 0 24 24">
          <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
          <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
          <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z" />
          <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
        </svg>
        Sign In
      </button>
    </div>

    <div className="flex items-center justify-between mb-4">
      <h3 className="text-xs font-bold tracking-widest text-slate-400 uppercase">Available Tracks ({songs.length})</h3>
    </div>

    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-12">
      {songs.map((song) => {
        const difficulty = song.difficulty || "Medium";

        return (
          <div
            key={song.id}
            onClick={() => onSelectSong(song)}
            className="bg-slate-200 border border-slate-200/60 rounded-2xl p-4 hover:shadow-xl hover:-translate-y-0.5 transition-all duration-300 cursor-pointer flex flex-col justify-between h-36 relative overflow-hidden group shadow-sm"
            style={{
              backgroundImage: `url(${song.coverUrl})`,
              backgroundSize: 'cover',
              backgroundPosition: 'center'
            }}
          >
            <div className="absolute inset-0 bg-gradient-to-r from-white/95 via-white/80 to-transparent z-0 transition-all duration-300 group-hover:via-white/70" />

            <div className="flex justify-between items-start z-10 w-full">
              <div className="flex items-center gap-2.5 max-w-[62%]">
                <img src={song.artistAvatar || 'https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=100'} alt={song.artist} className="w-8 h-8 rounded-full object-cover border border-slate-200/60 shadow-md shrink-0" />
                <div className="overflow-hidden">
                  <h4 className="font-bold text-sm text-slate-900 group-hover:text-orange-500 transition-colors truncate">{song.title}</h4>
                  <p className="text-[11px] text-slate-500 font-semibold truncate underline underline-offset-2 decoration-slate-300">{song.artist}</p>
                </div>
              </div>

              <div className="text-right shrink-0 bg-white/85 backdrop-blur-md px-2.5 py-1 rounded-xl border border-white/60 shadow-sm">
                <div className="flex items-center gap-0.5 text-amber-500">
                  <Star className="w-3 h-3 fill-amber-400 stroke-amber-500" />
                  <span className="font-bold text-xs text-slate-800">{song.rating || "4.5"}</span>
                  <ChevronRight className="w-3 h-3 text-slate-400" />
                </div>
                <span className="text-[9px] text-slate-500 font-mono font-semibold">{song.views || "1.2k"} views</span>
              </div>
            </div>

            <div className="flex justify-between items-center z-10 mt-auto pt-2 border-t border-slate-200/50 w-full">
              <div className="flex gap-1.5">
                <span className="text-[10px] font-mono font-bold text-orange-600 bg-white/90 border border-orange-100/60 px-2 py-0.5 rounded-md shadow-sm">Key: {song.key}</span>
                <span className="text-[10px] font-sans font-medium bg-white/90 text-slate-600 border border-slate-200/40 px-2 py-0.5 rounded-md shadow-sm">{song.genre}</span>
              </div>
              <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md shadow-sm tracking-wide ${getDifficultyBadgeColor(difficulty)}`}>
                {difficulty}
              </span>
            </div>
          </div>
        );
      })}

      <div className="border-2 border-dashed border-slate-200 bg-gradient-to-br from-white to-orange-50/20 hover:border-orange-400/60 hover:bg-orange-50/30 rounded-2xl p-4 flex flex-col justify-between h-36 transition-all duration-300 cursor-not-allowed group shadow-sm select-none">
        <div className="flex justify-between items-start">
          <div className="p-2 bg-orange-50 border border-orange-100 text-orange-500 rounded-xl group-hover:bg-orange-500 group-hover:text-white group-hover:border-orange-500 transition-all duration-300 shadow-sm">
            <Compass className="w-4 h-4" />
          </div>
          <span className="text-[9px] font-bold font-mono tracking-wider text-orange-600 bg-orange-50 border border-orange-100 px-2 py-0.5 rounded-md uppercase">
            Smart Mix
          </span>
        </div>

        <div className="mt-auto">
          <h4 className="font-extrabold text-sm text-slate-800 group-hover:text-orange-600 transition-colors flex items-center gap-1">
            Explore Recommendations
            <ArrowRight className="w-3.5 h-3.5 text-slate-400 group-hover:text-orange-500 transition-all duration-300 transform group-hover:translate-x-1" />
          </h4>
          <p className="text-[11px] text-slate-400 font-medium mt-0.5 leading-tight">
            Get personalized chord engines based on your dynamic play history.
          </p>
        </div>
      </div>
    </div>
  </div>
);

const ChordViewer = ({ song, isPlaying, onTogglePlay, onBack, videoRef }) => (
  <div className="max-w-3xl mx-auto w-full bg-white border border-slate-200 rounded-3xl p-10 shadow-sm relative my-4">
    <button
      onClick={onBack}
      className="absolute top-8 right-8 text-xs font-bold text-slate-400 hover:text-orange-500 transition-colors flex items-center gap-1.5 bg-slate-50 border border-slate-200 px-3 py-1.5 rounded-xl shadow-sm z-20"
    >
      <ArrowLeft className="w-3.5 h-3.5" /> Back to Catalog
    </button>

    <div className="mb-8 pb-6 border-b border-slate-100 flex items-center gap-4">
      <img
        src={song.artistAvatar || 'https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=100'}
        alt={song.artist}
        className="w-12 h-12 rounded-full object-cover border-2 border-orange-100"
      />
      <div>
        <h2 className="text-2xl font-black text-slate-900 tracking-tight">{song.title}</h2>
        <p className="text-sm text-slate-500">Artist: <span className="font-bold text-slate-800">{song.artist}</span></p>
        <div className="flex gap-2 mt-2">
          <span id="chord_key" className="text-[10px] font-mono bg-orange-500 text-white px-2.5 py-1 rounded-md font-bold shadow-sm">Key: {song.key}</span>
          <span className="text-[10px] font-mono bg-slate-50 border border-slate-200 text-slate-500 px-2.5 py-1 rounded-md font-medium">Genre: {song.genre}</span>
        </div>
      </div>
    </div>

    <div className="bg-[#fffdfa] p-8 rounded-2xl border border-orange-100/40 shadow-inner">
      <pre className="font-mono text-sm leading-relaxed text-slate-700 overflow-x-auto whitespace-pre">
        {song.chordsText}
      </pre>
    </div>

    <div className="fixed bottom-6 right-6 w-72 aspect-video bg-black rounded-xl overflow-hidden shadow-2xl border-4 border-slate-900 z-50 transition-all hover:scale-105 group">
      <video
        ref={videoRef}
        src={song.videoUrl}
        controls
        onPlay={() => onTogglePlay(true)}
        onPause={() => onTogglePlay(false)}
        className="w-full h-full object-cover"
      />
      <div className="absolute top-2 left-2 bg-black/60 text-white text-[10px] px-2 py-0.5 rounded font-sans opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none">
        Lyria 3 Engine
      </div>
    </div>
  </div>
);

const Footer = () => (
  <footer className="w-full border-t border-slate-200/60 pt-4 mt-auto flex flex-col md:flex-row justify-between items-center text-[11px] text-slate-500 px-4 gap-3 z-10">
    <div className="flex gap-4 font-medium items-center">
      <span className="text-slate-400">Stein Chords Library</span>
      <a href="#about" className="hover:text-orange-500 transition-colors">About</a>
      <a href="#contact" className="hover:text-orange-500 transition-colors">Contact</a>
      <a href="#support" className="hover:text-orange-500 transition-colors">Support</a>
    </div>
    <div className="flex gap-4 items-center font-bold text-slate-700">
      <div className="flex gap-1.5 items-center text-slate-900 border-b-2 border-slate-800 pb-0.5">
        <Users className="w-3.5 h-3.5" /> Community
      </div>
      <a href="#forums" className="text-slate-400 font-medium hover:text-orange-500 transition-colors flex items-center gap-1.5">
        <MessageSquareText className="w-3.5 h-3.5" /> Forums
      </a>
      <a href="#blog" className="text-slate-400 font-medium hover:text-orange-500 transition-colors flex items-center gap-1.5">
        <BookOpenText className="w-3.5 h-3.5" /> Blog
      </a>
    </div>
  </footer>
);

// --- Main Application Component ---

export default function App() {
  const [selectedSong, setSelectedSong] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const videoRef = useRef(null);

  /**
   * Deep Linking Hydration:
   * Intercepts URL parameters on initial mount to route users directly to a specific song view,
   * bypassing the general catalog. Essential for external bots and sharing features.
   */
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const songParam = params.get('song');

    if (songParam) {
      const paramSlug = createSlug(songParam);
      const foundSong = songsData.find(
        (song) => createSlug(song.title) === paramSlug || String(song.id) === songParam
      );

      if (foundSong) {
        setSelectedSong(foundSong);
        setIsPlaying(true);
      }
    }
  }, []);

  /**
   * Media State Synchronization:
   * Keeps the React state in sync with the native HTML5 media API.
   * A promise catch block is implemented to gracefully handle environments 
   * where autoplay policies block immediate playback.
   */
  useEffect(() => {
    if (!videoRef.current) return;

    if (isPlaying) {
      videoRef.current.play().catch(() => setIsPlaying(false));
    } else {
      videoRef.current.pause();
    }
  }, [isPlaying, selectedSong]);

  const handleSongSelect = (song) => {
    setSelectedSong(song);
    setIsPlaying(true);
    window.history.pushState(null, '', `?song=${createSlug(song.title)}`);
  };

  const handleBackToCatalog = () => {
    setSelectedSong(null);
    setIsPlaying(false);
    window.history.pushState(null, '', '/');
  };

  return (
    <div className="flex h-screen bg-slate-100/60 font-sans text-slate-800 overflow-hidden">
      <Sidebar
        selectedSong={selectedSong}
        isPlaying={isPlaying}
        onTogglePlay={() => setIsPlaying(!isPlaying)}
      />

      <main className="flex-1 flex flex-col overflow-hidden bg-slate-50/50 relative">
        <TopNavigation selectedSong={selectedSong} />

        <div className="flex-1 p-8 overflow-y-auto flex flex-col justify-between">
          {!selectedSong ? (
            <CatalogGrid songs={songsData} onSelectSong={handleSongSelect} />
          ) : (
            <ChordViewer
              song={selectedSong}
              isPlaying={isPlaying}
              onTogglePlay={setIsPlaying}
              onBack={handleBackToCatalog}
              videoRef={videoRef}
            />
          )}
          
          <Footer />
        </div>
      </main>
    </div>
  );
}