import React, { useEffect, useRef, useState } from 'react';
import { Camera, RefreshCw } from 'lucide-react';

const LiveFeed = () => {
    const [isCameraActive, setIsCameraActive] = useState(true);

    return (
        <div className="h-full flex flex-col">
            <div className="flex justify-between items-center mb-6">
                <div>
                    <h1 className="text-3xl font-bold text-white mb-2">Live Surveillance</h1>
                    <p className="text-gray-400">Real-time face recognition feed.</p>
                </div>
                <div className="flex gap-3">
                    <div className="flex items-center gap-2 px-4 py-2 bg-dark-card border border-dark-border rounded-lg">
                        <div className={`w-3 h-3 rounded-full ${isCameraActive ? 'bg-neon-green animate-pulse' : 'bg-red-500'}`} />
                        <span className="text-sm font-medium text-gray-300">{isCameraActive ? 'SYSTEM ONLINE' : 'OFFLINE'}</span>
                    </div>
                    <button onClick={() => window.location.reload()} className="p-2 bg-neon-blue/10 text-neon-blue rounded-lg hover:bg-neon-blue hover:text-black transition-colors">
                        <RefreshCw size={20} />
                    </button>
                </div>
            </div>

            <div className="flex-1 relative rounded-2xl overflow-hidden border border-neon-blue/30 shadow-[0_0_30px_rgba(0,243,255,0.1)] bg-black flex items-center justify-center">
                {/* MJPEG Stream from Server */}
                <img
                    src="/video_feed"
                    alt="Live Feed"
                    className="w-full h-full object-contain"
                    onError={() => setIsCameraActive(false)}
                    onLoad={() => setIsCameraActive(true)}
                />

                {/* HUD Overlay Elements */}
                <div className="absolute top-4 left-4 text-white font-mono text-xs font-bold tracking-widest drop-shadow-md">
                    REC: LIVE <br />
                    MODE: RECOGNITION
                </div>
                <div className="absolute bottom-4 right-4 text-white font-mono text-xs font-bold tracking-widest text-right drop-shadow-md">
                    CAM_ID: 01 <br />
                    LOC: MAIN_ENTRANCE
                </div>

                {/* Corner Brackets */}
                <div className="absolute top-4 right-4 w-16 h-16 border-t-2 border-r-2 border-neon-blue/50 rounded-tr-xl" />
                <div className="absolute bottom-4 left-4 w-16 h-16 border-b-2 border-l-2 border-neon-blue/50 rounded-bl-xl" />
            </div>
        </div>
    );
};

export default LiveFeed;
