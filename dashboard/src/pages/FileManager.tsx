import React, { useState, useEffect, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { 
  CloudUpload, File, Trash2, CheckCircle2, 
  XCircle, Loader2, Search, Filter, 
  FileText, HardDrive, Info
} from 'lucide-react';
import { motion, AnimatePresence } from 'motion/react';
import { toast, Toaster } from 'sonner';
import { API } from '../services/api';
import { RagDocument } from '../types';
import { cn } from '../lib/utils';

const FileManager: React.FC = () => {
  const [files, setFiles] = useState<RagDocument[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [searchQuery, setSearchQuery] = useState('');

  const loadFiles = async () => {
    const f = await API.getRagFiles();
    setFiles(f);
  };

  useEffect(() => {
    loadFiles();
  }, []);

  const onDrop = useCallback(async (acceptedFiles: File[]) => {
    setIsUploading(true);
    setUploadProgress(0);

    // Simulated multi-step progress for visual feedback
    const interval = setInterval(() => {
      setUploadProgress(prev => Math.min(prev + 10, 90));
    }, 200);

    try {
      for (const file of acceptedFiles) {
        await API.uploadRagFile(file);
        toast.success(`Success: ${file.name} indexed and ready.`);
      }
      clearInterval(interval);
      setUploadProgress(100);
      setTimeout(() => {
        setIsUploading(false);
        setUploadProgress(0);
        loadFiles();
      }, 500);
    } catch (err) {
      clearInterval(interval);
      setIsUploading(false);
      toast.error('System Failure: RAG indexer unavailable.');
    }
  }, []);

  const handleDelete = async (id: number, name: string) => {
    try {
      await API.deleteRagFile(id);
      toast.info(`Deleted: ${name} removed from Knowledge Base.`);
      loadFiles();
    } catch {
      toast.error('Error: Could not purge file from vector database.');
    }
  };

  const { getRootProps, getInputProps, isDragActive } = useDropzone({ 
    onDrop: (acceptedFiles) => onDrop(acceptedFiles),
    accept: {
      'application/pdf': ['.pdf'],
      'text/plain': ['.txt'],
      'text/markdown': ['.md']
    }
  } as any);

  const filteredFiles = files.filter(f => f.name.toLowerCase().includes(searchQuery.toLowerCase()));

  return (
    <div className="space-y-8 pb-20">
      <Toaster position="bottom-right" theme="dark" />
      
      <header>
        <h2 className="font-display font-bold text-3xl text-white tracking-tight">RAG Knowledge Base</h2>
        <p className="text-slate-400">Inject documents into the robot's long-term semantic memory</p>
      </header>

      <section className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Upload Zone */}
        <div className="lg:col-span-8 space-y-6">
          <div 
            {...getRootProps()} 
            className={cn(
              "group relative overflow-hidden transition-all duration-500 cursor-pointer rounded-2xl flex flex-col items-center justify-center p-12 text-center border-2 border-dashed min-h-[300px]",
              isDragActive ? "border-teal-400 bg-teal-500/10 scale-[1.02]" : "border-white/10 bg-navy-900/40 hover:bg-white/5 hover:border-white/20"
            )}
          >
            <div className="relative z-10 space-y-4">
              <div className="w-16 h-16 rounded-full bg-navy-800 flex items-center justify-center mx-auto border border-white/5 shadow-2xl group-hover:scale-110 transition-transform">
                <CloudUpload className={cn("w-8 h-8", isDragActive ? "text-teal-400" : "text-slate-400 group-hover:text-teal-400/80")} />
              </div>
              <div>
                <h3 className="font-display font-bold text-xl text-white uppercase tracking-tight">
                  {isDragActive ? "Drop System Payloads" : "Drop Data Packets Here"}
                </h3>
                <p className="text-sm text-slate-500 max-w-xs mx-auto mt-2">
                  Semantic indexer accepts PDF, TXT, or MD formats. Max payload: 500MB.
                </p>
              </div>
              <input {...getInputProps()} />
            </div>

            {/* Background decorative scan lines */}
            <div className="absolute inset-0 opacity-10 pointer-events-none bg-[linear-gradient(rgba(0,0,0,0)_50%,rgba(20,184,166,0.1)_50%)] bg-[length:100%_4px]" />
          </div>

          <div className="glass-card overflow-hidden">
            <div className="p-4 border-b border-white/5 bg-white/5 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Search className="w-4 h-4 text-slate-500" />
                <input 
                  type="text" 
                  placeholder="Search index metadata..." 
                  className="bg-transparent border-none focus:ring-0 text-sm text-white w-64 placeholder:text-slate-500"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
              </div>
              <div className="flex items-center gap-2">
                 <Filter className="w-4 h-4 text-slate-500" />
                 <span className="text-[10px] font-bold text-slate-500 uppercase tracking-widest">v_db_state: synced</span>
              </div>
            </div>

            <div className="w-full overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-navy-900/30">
                    <th className="px-6 py-4 text-[10px] font-bold text-slate-500 uppercase tracking-widest border-b border-white/5">Document Name</th>
                    <th className="px-6 py-4 text-[10px] font-bold text-slate-500 uppercase tracking-widest border-b border-white/5">Storage Identity</th>
                    <th className="px-6 py-4 text-[10px] font-bold text-slate-500 uppercase tracking-widest border-b border-white/5">Timestamp</th>
                    <th className="px-6 py-4 text-[10px] font-bold text-slate-500 uppercase tracking-widest border-b border-white/5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  <AnimatePresence mode="popLayout">
                    {filteredFiles.map((file) => (
                        <motion.tr 
                          layout
                          initial={{ opacity: 0, y: 10 }}
                          animate={{ opacity: 1, y: 0 }}
                          exit={{ opacity: 0, scale: 0.95 }}
                          key={file.id} 
                          className="hover:bg-white/5 transition-colors group"
                        >
                          <td className="px-6 py-4">
                            <div className="flex items-center gap-3">
                              <FileText className="w-4 h-4 text-teal-500/60" />
                              <span className="text-sm font-medium text-slate-200 group-hover:text-white transition-colors">{file.name}</span>
                            </div>
                          </td>
                          <td className="px-6 py-4">
                            <span className="text-xs font-mono text-slate-500">{(file.size / 1024 / 1024).toFixed(2)} MB</span>
                          </td>
                          <td className="px-6 py-4">
                            <span className="text-xs text-slate-500 uppercase">{new Date(file.upload_date).toLocaleDateString()}</span>
                          </td>
                          <td className="px-6 py-4 text-right">
                            <button 
                              onClick={() => handleDelete(file.id, file.name)}
                              className="p-2 text-slate-400 hover:text-red-400 hover:bg-red-400/10 rounded-lg transition-all"
                            >
                              <Trash2 className="w-4 h-4" />
                            </button>
                          </td>
                        </motion.tr>
                    ))}
                  </AnimatePresence>
                </tbody>
              </table>
              {filteredFiles.length === 0 && (
                <div className="p-12 text-center space-y-4">
                  <HardDrive className="w-12 h-12 text-slate-700 mx-auto opacity-20" />
                  <p className="text-slate-500 font-mono text-xs uppercase tracking-widest">Kernel Cache Empty</p>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Sidebar Status Info */}
        <div className="lg:col-span-4 space-y-6">
          <AnimatePresence>
            {isUploading && (
              <motion.div 
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.9 }}
                className="glass-card p-6 bg-teal-500/5 ring-1 ring-teal-500/30"
              >
                <div className="flex items-center gap-4 mb-4">
                  <Loader2 className="w-6 h-6 text-teal-400 animate-spin" />
                  <div>
                    <h3 className="text-sm font-bold text-white uppercase tracking-tight">INGESTING PACKETS</h3>
                    <p className="text-[10px] text-teal-500 uppercase font-mono tracking-widest">Vector Embedding ACTIVE</p>
                  </div>
                </div>
                <div className="space-y-2">
                  <div className="flex justify-between text-[10px] font-bold text-slate-400">
                    <span>INDEXING PROGRESS</span>
                    <span>{uploadProgress}%</span>
                  </div>
                  <div className="h-1.5 w-full bg-white/5 rounded-full overflow-hidden">
                    <motion.div 
                      initial={{ width: 0 }}
                      animate={{ width: `${uploadProgress}%` }}
                      className="h-full bg-teal-500 shadow-[0_0_12px_rgba(20,184,166,0.6)]" 
                    />
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          <div className="glass-card p-6 divide-y divide-white/5 space-y-6">
            <h3 className="font-display font-semibold text-white mb-2">Vector DB Health</h3>
            <div className="pt-4 space-y-4">
              <StatusRow label="Semantic Items" value="1,248" />
              <StatusRow label="Avg Retrieval" value="12ms" />
              <StatusRow label="Embedding Model" value="GTE-Large" />
              <StatusRow label="Cache Precision" value="99.2%" />
            </div>
            <div className="pt-6 relative group">
              <div className="p-4 bg-navy-950/50 rounded-xl border border-white/5 text-xs text-slate-400 flex gap-3">
                <Info className="w-12 h-12 text-teal-500/40 shrink-0" />
                <p>
                  Documents are automatically chunked and embedded using the <span className="text-teal-400">HuggingFace</span> pipeline. 
                  Once indexed, Deskmate can use this data for context-aware responses (RAG).
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
};

const StatusRow: React.FC<{ label: string; value: string }> = ({ label, value }) => (
  <div className="flex justify-between items-center">
    <span className="text-[10px] font-bold text-slate-500 uppercase tracking-widest">{label}</span>
    <span className="font-mono text-sm text-teal-400">{value}</span>
  </div>
);

export default FileManager;
