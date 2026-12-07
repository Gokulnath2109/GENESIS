"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { BookOpenCheck, Download, ExternalLink, Eye } from "lucide-react";
import { toast } from "sonner";
import { reportService } from "@/services/report.service";
import type { ReportExportFormat, ResearchReport } from "@/types";
import { ReportValidationBadge } from "@/components/layout/status-badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/ui/state-panels";
import { formatDate } from "@/utils/format";

export default function ReportsPage() {
  const [previewReport, setPreviewReport] = useState<ResearchReport | null>(null);

  const {
    data: reports = [],
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ["reports"],
    queryFn: () => reportService.listReports(),
  });

  const handleExport = async (report: ResearchReport, format: ReportExportFormat) => {
    try {
      await reportService.downloadReport(report, format);
      toast.success(`Exported ${format.toUpperCase()} for "${report.title}".`);
    } catch (err) {
      toast.error((err as { message?: string })?.message || "Export failed.");
    }
  };

  if (isLoading) return <LoadingPanel label="Loading research reports..." />;
  if (isError) {
    return (
      <ErrorPanel
        message={(error as { message?: string })?.message || "Failed to load reports."}
        onRetry={() => refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900 dark:text-slate-100">
          Research Reports Library
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Preview synthesized scientific reports, inspect citations, and export supported formats.
        </p>
      </div>

      {reports.length === 0 ? (
        <EmptyPanel
          title="No research reports generated"
          description="Completed multi-agent research workflows will publish validated reports here."
        />
      ) : (
        <div className="grid gap-4">
          {reports.map((report) => (
            <Card key={report.id}>
              <CardHeader>
                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <BookOpenCheck className="h-4 w-4 text-sky-500" />
                      <CardTitle>{report.title}</CardTitle>
                    </div>
                    <CardDescription>
                      Project:{" "}
                      <Link
                        href={`/research/${report.projectId}`}
                        className="text-sky-600 hover:underline dark:text-sky-400"
                      >
                        {report.projectTitle}
                      </Link>{" "}
                      • Created {formatDate(report.createdAt)}
                    </CardDescription>
                  </div>
                  <ReportValidationBadge status={report.validationStatus} />
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="text-sm text-slate-600 dark:text-slate-300">
                  {report.summary}
                </p>

                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3 dark:border-slate-800">
                  <span className="text-xs text-slate-500">
                    {report.references.length} peer-reviewed references
                  </span>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => setPreviewReport(report)}
                    >
                      <Eye className="h-3.5 w-3.5" />
                      Preview & References
                    </Button>
                    {report.supportedExports.includes("pdf") && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleExport(report, "pdf")}
                      >
                        <Download className="h-3.5 w-3.5" />
                        PDF
                      </Button>
                    )}
                    {report.supportedExports.includes("docx") && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleExport(report, "docx")}
                      >
                        <Download className="h-3.5 w-3.5" />
                        DOCX
                      </Button>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Dialog
        open={!!previewReport}
        onOpenChange={(open) => !open && setPreviewReport(null)}
        title={previewReport?.title ?? "Report Preview"}
        description={previewReport?.projectTitle}
        maxWidthClass="max-w-2xl"
      >
        {previewReport && (
          <div className="max-h-[70vh] space-y-4 overflow-y-auto pr-1 text-sm">
            <pre className="whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-4 font-sans text-xs leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
              {previewReport.contentMarkdown}
            </pre>

            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                References
              </h4>
              <ol className="mt-2 list-decimal space-y-1.5 pl-5 text-xs text-slate-600 dark:text-slate-300">
                {previewReport.references.map((ref) => (
                  <li key={ref}>{ref}</li>
                ))}
              </ol>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Link href={`/research/${previewReport.projectId}`}>
                <Button variant="outline" size="sm">
                  <ExternalLink className="h-3.5 w-3.5" />
                  Open Project Workspace
                </Button>
              </Link>
              <Button size="sm" onClick={() => setPreviewReport(null)}>
                Close
              </Button>
            </div>
          </div>
        )}
      </Dialog>
    </div>
  );
}
