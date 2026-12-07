"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, FileText, Trash2, UploadCloud } from "lucide-react";
import { toast } from "sonner";
import {
  ALLOWED_DOCUMENT_EXTENSIONS,
  validateResearchFile,
} from "@/schemas";
import { documentService } from "@/services/document.service";
import { researchService } from "@/services/research.service";
import { DocumentStatusBadge } from "@/components/layout/status-badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Select } from "@/components/ui/input";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/ui/state-panels";
import { cn } from "@/utils/cn";
import { formatBytes, formatDateTime } from "@/utils/format";

export default function DocumentsPage() {
  const queryClient = useQueryClient();
  const [selectedProjectId, setSelectedProjectId] = useState<string>("");
  const [dragActive, setDragActive] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [deleteTargetId, setDeleteTargetId] = useState<string | null>(null);

  const { data: projects = [] } = useQuery({
    queryKey: ["projects"],
    queryFn: () => researchService.listProjects(),
  });

  const {
    data: documents = [],
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ["documents"],
    queryFn: () => documentService.listDocuments(),
  });

  const uploadMutation = useMutation({
    mutationFn: (file: File) =>
      documentService.uploadDocument(
        file,
        selectedProjectId || projects[0]?.id,
        (pct) => setUploadProgress(pct)
      ),
    onSuccess: (doc) => {
      toast.success(`Uploaded "${doc.fileName}". Status: Uploaded (awaiting scientific ingestion).`);
      setUploadProgress(null);
      queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
    onError: (err: { message?: string }) => {
      toast.error(err?.message || "Document upload failed.");
      setUploadProgress(null);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => documentService.deleteDocument(id),
    onSuccess: () => {
      toast.success("Document deleted.");
      setDeleteTargetId(null);
      queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
    onError: (err: { message?: string }) => {
      toast.error(err?.message || "Failed to delete document.");
    },
  });

  const handleFiles = (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    const file = fileList[0];
    const check = validateResearchFile(file);
    if (!check.valid) {
      toast.error(check.error || "Invalid file.");
      return;
    }
    uploadMutation.mutate(file);
  };

  if (isLoading) return <LoadingPanel label="Loading research documents..." />;
  if (isError) {
    return (
      <ErrorPanel
        message={(error as { message?: string })?.message || "Failed to load documents."}
        onRetry={() => refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900 dark:text-slate-100">
          Research Document Manager
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Upload peer-reviewed PDFs and scientific datasets. Uploaded files are tracked separately from backend parsing and scientific extraction.
        </p>
      </div>

      {/* Upload Dropzone */}
      <Card>
        <CardHeader>
          <CardTitle>Upload Scientific Documents</CardTitle>
          <CardDescription>
            Supported formats: {ALLOWED_DOCUMENT_EXTENSIONS.join(", ")} (Max 25 MB per file)
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <span className="text-xs font-medium text-slate-500">Target Project:</span>
            <Select
              value={selectedProjectId || projects[0]?.id || ""}
              onChange={(e) => setSelectedProjectId(e.target.value)}
              className="sm:w-80"
              aria-label="Target research project"
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title}
                </option>
              ))}
            </Select>
          </div>

          <label
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              handleFiles(e.dataTransfer.files);
            }}
            className={cn(
              "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed p-8 text-center transition-colors",
              dragActive
                ? "border-sky-500 bg-sky-50/50 dark:bg-sky-950/30"
                : "border-slate-300 hover:border-sky-400 dark:border-slate-700"
            )}
          >
            <UploadCloud className="h-8 w-8 text-sky-500" />
            <p className="text-sm font-medium text-slate-800 dark:text-slate-200">
              Drag and drop a PDF or dataset here, or click to browse
            </p>
            <p className="text-xs text-slate-500">
              Client-side type and size validation runs before upload
            </p>
            <input
              type="file"
              accept=".pdf,.csv,.json,.txt,.bib"
              onChange={(e) => handleFiles(e.target.files)}
              className="hidden"
            />
          </label>

          {uploadProgress !== null && (
            <div className="space-y-1">
              <div className="flex justify-between text-xs text-slate-500">
                <span>Uploading document...</span>
                <span className="font-mono">{uploadProgress}%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                <div
                  className="h-full bg-sky-500 transition-all"
                  style={{ width: `${uploadProgress}%` }}
                />
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Document List */}
      {documents.length === 0 ? (
        <EmptyPanel
          title="No documents uploaded"
          description="Upload research papers or CSV datasets to begin corpus ingestion."
        />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Document Repository ({documents.length})</CardTitle>
          </CardHeader>
          <CardContent className="divide-y divide-slate-100 dark:divide-slate-800">
            {documents.map((doc) => (
              <div
                key={doc.id}
                className="flex flex-col justify-between gap-3 py-3.5 sm:flex-row sm:items-center"
              >
                <div className="flex min-w-0 items-start gap-3">
                  <FileText className="mt-0.5 h-5 w-5 shrink-0 text-sky-500" />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">
                      {doc.fileName}
                    </p>
                    <p className="text-xs text-slate-500">
                      {formatBytes(doc.fileSizeBytes)} • {doc.fileType} • Uploaded{" "}
                      {formatDateTime(doc.uploadedAt)}
                    </p>
                    {doc.errorMessage && (
                      <p className="mt-1 flex items-center gap-1 text-xs text-rose-500">
                        <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                        {doc.errorMessage}
                      </p>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <DocumentStatusBadge status={doc.status} />
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={`Delete ${doc.fileName}`}
                    onClick={() => setDeleteTargetId(doc.id)}
                  >
                    <Trash2 className="h-4 w-4 text-rose-500" />
                  </Button>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <Dialog
        open={!!deleteTargetId}
        onOpenChange={(open) => !open && setDeleteTargetId(null)}
        title="Delete Uploaded Document"
        description="Are you sure you want to remove this document from the repository?"
      >
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => setDeleteTargetId(null)}>
            Cancel
          </Button>
          <Button
            variant="destructive"
            disabled={deleteMutation.isPending}
            onClick={() => deleteTargetId && deleteMutation.mutate(deleteTargetId)}
          >
            {deleteMutation.isPending ? "Deleting..." : "Delete Document"}
          </Button>
        </div>
      </Dialog>
    </div>
  );
}
