import type { Metadata } from "next";
import { GlobalReportHost } from "@/components/feedback/GlobalReportHost";
import "./globals.css";

export const metadata: Metadata = {
  title: "Exam4CET6WAI — Score-ROI CET-6 Prep",
  description:
    "Closed-loop PDCA CET-6 preparation with ROI recommendations, structured exam practice, score drill-down, and context-aware audio AI chat.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased min-h-screen">
        <GlobalReportHost>{children}</GlobalReportHost>
      </body>
    </html>
  );
}
