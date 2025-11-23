import React, { useState, useEffect } from 'react';
import { Calendar as CalendarIcon, Download, Filter } from 'lucide-react';
import axios from 'axios';

const Attendance = () => {
    const [activeTab, setActiveTab] = useState('daily');
    const [records, setRecords] = useState([]);

    useEffect(() => {
        fetchAttendance();
    }, [activeTab]);

    const fetchAttendance = async () => {
        try {
            // Currently only daily is implemented in backend
            const res = await axios.get('http://localhost:5001/api/attendance/daily');
            setRecords(res.data);
        } catch (err) {
            console.error("Error fetching attendance:", err);
        }
    };

    return (
        <div className="space-y-6">
            <div className="flex justify-between items-center">
                <div>
                    <h1 className="text-3xl font-bold text-white mb-2">Attendance Reports</h1>
                    <p className="text-gray-400">View and export attendance records.</p>
                </div>
                <div className="flex gap-2">
                    <button className="bg-dark-card border border-dark-border hover:bg-white/5 text-white px-4 py-2 rounded-lg flex items-center gap-2 transition-colors">
                        <Filter size={18} /> Filter
                    </button>
                    <button className="bg-neon-blue/10 text-neon-blue border border-neon-blue/50 hover:bg-neon-blue hover:text-black px-4 py-2 rounded-lg flex items-center gap-2 transition-colors">
                        <Download size={18} /> Export CSV
                    </button>
                </div>
            </div>

            {/* Tabs */}
            <div className="flex border-b border-dark-border">
                <button
                    onClick={() => setActiveTab('daily')}
                    className={`px-6 py-3 font-medium text-sm transition-colors relative ${activeTab === 'daily' ? 'text-neon-blue' : 'text-gray-400 hover:text-white'
                        }`}
                >
                    Daily View
                    {activeTab === 'daily' && <div className="absolute bottom-0 left-0 w-full h-0.5 bg-neon-blue shadow-[0_0_10px_#00f3ff]" />}
                </button>
                <button
                    onClick={() => setActiveTab('monthly')}
                    className={`px-6 py-3 font-medium text-sm transition-colors relative ${activeTab === 'monthly' ? 'text-neon-blue' : 'text-gray-400 hover:text-white'
                        }`}
                >
                    Monthly Report
                    {activeTab === 'monthly' && <div className="absolute bottom-0 left-0 w-full h-0.5 bg-neon-blue shadow-[0_0_10px_#00f3ff]" />}
                </button>
            </div>

            {/* Content */}
            <div className="glass-panel overflow-hidden">
                <table className="w-full text-left">
                    <thead className="bg-white/5 text-gray-400 text-sm uppercase tracking-wider">
                        <tr>
                            <th className="p-4">Date</th>
                            <th className="p-4">Employee</th>
                            <th className="p-4">Entry Time</th>
                            <th className="p-4">Work Time</th>
                            <th className="p-4">Break Time</th>
                            <th className="p-4">Status</th>
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-dark-border text-gray-300">
                        {records.length === 0 ? (
                            <tr>
                                <td colSpan="6" className="p-8 text-center text-gray-500">No attendance records found for today.</td>
                            </tr>
                        ) : (
                            records.map((r, i) => (
                                <tr key={i} className="hover:bg-white/5 transition-colors">
                                    <td className="p-4 text-gray-400">{r.date}</td>
                                    <td className="p-4">
                                        <div className="flex items-center gap-3">
                                            <div className="w-8 h-8 rounded-full bg-gray-700 flex items-center justify-center text-xs font-bold text-white overflow-hidden">
                                                {r.image_path ? (
                                                    <img src={`http://localhost:5001/images/${r.image_path.split('/').pop()}`} alt={r.name} className="w-full h-full object-cover" />
                                                ) : (
                                                    r.name.substring(0, 2).toUpperCase()
                                                )}
                                            </div>
                                            <div>
                                                <div className="font-medium text-white">{r.name}</div>
                                                <div className="text-xs text-gray-500">{r.department}</div>
                                            </div>
                                        </div>
                                    </td>
                                    <td className="p-4 text-neon-blue font-mono">{r.first_in || '-'}</td>
                                    <td className="p-4 text-gray-300 font-mono">{r.work_hours || '0h 0m'}</td>
                                    <td className="p-4 text-gray-400 font-mono">{r.break_hours || '0h 0m'}</td>
                                    <td className="p-4">
                                        <span className={`px-2 py-1 rounded-full text-xs font-medium border ${r.status === 'Present' ? 'bg-green-500/10 text-green-400 border-green-500/20' :
                                                r.status === 'Late' ? 'bg-yellow-500/10 text-yellow-400 border-yellow-500/20' :
                                                    'bg-red-500/10 text-red-400 border-red-500/20'
                                            }`}>
                                            {r.status}
                                        </span>
                                    </td>
                                </tr>
                            ))
                        )}
                    </tbody>
                </table>
            </div>
        </div>
    );
};

export default Attendance;
