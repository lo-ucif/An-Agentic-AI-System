import React, { useState } from 'react';
import { Sidebar } from './Sidebar';
import { Header } from './Header';
import type { NavSection } from '../../types/analysis';

interface DashboardLayoutProps {
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  onNewAnalysis: () => void;
  isAnalyzing: boolean;
  historyCount: number;
  children: React.ReactNode;
}

export const DashboardLayout: React.FC<DashboardLayoutProps> = ({
  activeSection,
  onSelectSection,
  onNewAnalysis,
  isAnalyzing,
  historyCount,
  children,
}) => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      <Sidebar
        activeSection={activeSection}
        onSelectSection={onSelectSection}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
        historyCount={historyCount}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <Header
          onNewAnalysis={onNewAnalysis}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
          isAnalyzing={isAnalyzing}
        />

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6">
          <div className="mx-auto max-w-7xl space-y-6">{children}</div>
        </main>
      </div>
    </div>
  );
};
