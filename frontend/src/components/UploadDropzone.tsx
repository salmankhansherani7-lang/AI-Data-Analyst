import React, { useRef, useState } from "react";
import { AlertCircle, CheckCircle2, FileSpreadsheet, FileText, Loader2, UploadCloud } from "lucide-react";
import { uploadFiles } from "../api/client";
import type { DatasetListItem } from "../types";

interface UploadDropzoneProps {
  onUploaded: (items: DatasetListItem[]) => void;
  compact?: boolean;
  darkMode?: boolean;
}

const FORMAT_CHIPS = [
  { label: "CSV", color: "bg-[#E9F7F2] text-[#21A67A]" },
  { label: "XLSX / XLS", color: "bg-[#EEF3FD] text-[#3765E8]" },
  { label: "JSON", color: "bg-[#F3EFFC] text-[#7955D9]" },
  { label: "TSV", color: "bg-[#EAF8F7] text-[#35B6B1]" },
  { label: "PARQUET", color: "bg-[#EEF3FD] text-[#3765E8]" },
  { label: "PDF (OCR)", color: "bg-[#FFF4E5] text-[#D97706]" },
  { label: "DOCX", color: "bg-[#EEF3FD] text-[#3765E8]" },
  { label: "TXT / XML", color: "bg-[#F1F5F9] text-[#475569]" },
];

export const UploadDropzone: React.FC<UploadDropzoneProps> = ({ onUploaded, compact, darkMode }) => {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [statusMsg, setStatusMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    const files = Array.from(fileList);
    setUploading(true);
    setProgress(25);
    setStatusMsg(null);

    const timer = setInterval(() => {
      setProgress((p) => (p < 85 ? p + 12 : p));
    }, 180);

    try {
      const res = await uploadFiles(files);
      clearInterval(timer);
      setProgress(100);
      if (res.errors?.length) {
        setStatusMsg({
          type: "error",
          text: res.errors.map((e) => `${e.file_name}: ${e.error}`).join(" | "),
        });
      } else {
        setStatusMsg({
          type: "success",
          text: `Uploaded ${res.uploaded.map((u) => u.name).join(", ")} successfully.`,
        });
      }
      if (res.uploaded?.length) {
        onUploaded(res.uploaded);
      }
    } catch (err: any) {
      clearInterval(timer);
      setProgress(0);
      setStatusMsg({ type: "error", text: err?.message || "Upload failed." });
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        handleFiles(e.dataTransfer.files);
      }}
      className={`rounded-2xl border-2 border-dashed transition-all ${compact ? "p-5" : "p-8"} ${
        dragging
          ? "border-[#3765E8] bg-[#EEF3FD]/60"
          : darkMode
          ? "border-slate-700 bg-slate-900"
          : "border-[#CBD5E1] bg-white hover:border-[#3765E8]"
      }`}
    >
      <input
        ref={inputRef}
        type="file"
        multiple
        accept=".csv,.xlsx,.xls,.json,.tsv,.parquet,.pdf,.txt,.docx,.xml"
        onChange={(e) => handleFiles(e.target.files)}
        className="hidden"
      />

      <div className="flex flex-col items-center text-center">
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#EEF3FD] text-[#3765E8]">
          {uploading ? <Loader2 className="h-6 w-6 animate-spin" /> : <UploadCloud className="h-6 w-6" />}
        </div>
        <h3 className={`text-base font-semibold ${darkMode ? "text-white" : "text-[#17243A]"}`}>
          Drop your dataset or document files here
        </h3>
        <p className="mt-1 max-w-lg text-xs text-[#8290A5]">
          Upload one or multiple files up to 50 MB each. Every KPI, chart, and AI answer is computed directly from your uploaded data.
        </p>

        <div className="mt-4 flex flex-wrap justify-center gap-1.5">
          {FORMAT_CHIPS.map((chip) => (
            <span
              key={chip.label}
              className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-semibold ${chip.color}`}
            >
              {chip.label.includes("PDF") || chip.label.includes("DOCX") ? (
                <FileText className="h-3 w-3" />
              ) : (
                <FileSpreadsheet className="h-3 w-3" />
              )}
              {chip.label}
            </span>
          ))}
        </div>

        <button
          type="button"
          disabled={uploading}
          onClick={() => inputRef.current?.click()}
          className="mt-5 inline-flex items-center gap-2 rounded-xl bg-[#3765E8] px-5 py-2.5 text-xs font-semibold text-white shadow-sm transition hover:bg-[#2954D1] disabled:opacity-60"
        >
          <UploadCloud className="h-4 w-4" />
          <span>{uploading ? "Processing Files..." : "Browse Files from Computer"}</span>
        </button>

        {uploading && (
          <div className="mt-4 w-full max-w-sm">
            <div className="h-2 w-full overflow-hidden rounded-full bg-[#E8EDF4]">
              <div
                className="h-full rounded-full bg-[#3765E8] transition-all duration-200"
                style={{ width: `${progress}%` }}
              />
            </div>
            <p className="mt-1 text-[11px] text-[#8290A5]">Validating & parsing... {progress}%</p>
          </div>
        )}

        {statusMsg && (
          <div
            className={`mt-4 flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-medium ${
              statusMsg.type === "success"
                ? "bg-[#E9F7F2] text-[#21A67A]"
                : "bg-red-50 text-red-700"
            }`}
          >
            {statusMsg.type === "success" ? (
              <CheckCircle2 className="h-4 w-4 shrink-0" />
            ) : (
              <AlertCircle className="h-4 w-4 shrink-0" />
            )}
            <span>{statusMsg.text}</span>
          </div>
        )}
      </div>
    </div>
  );
};

