import React, { useState, useEffect } from 'react';
import { useAuth } from './context/AuthContext';
import { LoginPage } from './pages/LoginPage';
import { Navbar } from './components/Navbar';
import { Sidebar, PageId } from './components/Sidebar';
import { QRScannerModal } from './components/QRScannerModal';

import { GalaxyCursorTrail } from './components/effects/GalaxyCursorTrail';
import { SelectionGreetingRobot } from './components/effects/SelectionGreetingRobot';

import { DashboardPage } from './pages/DashboardPage';
import { LabsPage } from './pages/LabsPage';
import { InventoryPage } from './pages/InventoryPage';
import { FaultsPage } from './pages/FaultsPage';
import { TransfersPage } from './pages/TransfersPage';
import { ExchangePage } from './pages/ExchangePage';
import { RequestsPage } from './pages/RequestsPage';
import { LifecyclePage } from './pages/LifecyclePage';
import { EwastePage } from './pages/EwastePage';
import { TimetablePage } from './pages/TimetablePage';
import { AIAssistantPage } from './pages/AIAssistantPage';
import { ReportsPage } from './pages/ReportsPage';
import { UsersPage } from './pages/UsersPage';
import { AuditLogsPage } from './pages/AuditLogsPage';
import { NetworkMonitorPage } from './pages/NetworkMonitorPage';
import { ComputerSetsPage } from './pages/ComputerSetsPage';
import { IntelligenceHubPage } from './pages/IntelligenceHubPage';
import { LogoutThankYouScreen } from './components/LogoutThankYouScreen';
import { WelcomeScreen } from './components/WelcomeScreen';
import { ErrorBoundary } from './components/ErrorBoundary';

export const App: React.FC = () => {
  const { user, isLoading, isLoggedOut, resetLogout, justLoggedIn, dismissWelcome } = useAuth();
  const [currentPage, setCurrentPage] = useState<PageId>('dashboard');
  const [exchangeTab, setExchangeTab] = useState<'INTERNAL' | 'EXTERNAL'>('INTERNAL');
  const [isQRScannerOpen, setIsQRScannerOpen] = useState(false);
  const [initialScanToken, setInitialScanToken] = useState<string>('');
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [initialFaultAssetId, setInitialFaultAssetId] = useState<number | null>(null);

  // Auto-detect direct QR scans via URL query parameter (e.g. ?scan=SMVITM-AI-PC-001 or ?asset=...)
  // Only opens item details after the user is authenticated (safe internal state — no external redirects)
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const scanParam = params.get('scan') || params.get('asset') || params.get('token') || params.get('tag');
    if (scanParam) {
      setInitialScanToken(scanParam);
      if (user) {
        setIsQRScannerOpen(true);
      }
    }
  }, [user]);

  // Always reset to role's Dashboard whenever authenticated user changes or logs out
  useEffect(() => {
    setCurrentPage('dashboard');
  }, [user?.id]);

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-900 text-white">
        <div className="flex flex-col items-center space-y-4">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-cyan-400"></div>
          <div className="text-sm font-semibold tracking-wide text-slate-300">
            Initializing SMVITM Inventory Management System...
          </div>
        </div>
      </div>
    );
  }

  // If user has just logged out, present the friendly AI Robot Logout Thank You Screen
  if (isLoggedOut) {
    return (
      <LogoutThankYouScreen
        onGoToLogin={() => resetLogout()}
        countdownSeconds={20}
      />
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  // 2-Second Personalized Welcome Screen on Fresh Login (Reference Images 1, 2, 3)
  if (justLoggedIn && user) {
    return (
      <WelcomeScreen
        user={user}
        onFinish={dismissWelcome}
      />
    );
  }

  const renderCurrentPage = () => {
    switch (currentPage) {
      case 'dashboard':
        return (
          <DashboardPage
            onNavigate={(page) => setCurrentPage(page)}
            onOpenQRScanner={() => setIsQRScannerOpen(true)}
            onOpenExchangeTab={(tab) => {
              setExchangeTab(tab);
              setCurrentPage('exchange');
            }}
          />
        );
      case 'exchange':
        return <ExchangePage initialTab={exchangeTab} />;
      case 'labs':
        return <LabsPage />;
      case 'inventory':
        return <InventoryPage />;
      case 'computer_sets':
        return <ComputerSetsPage />;
      case 'faults':
        return (
          <FaultsPage
            initialAssetId={initialFaultAssetId}
            onClearInitialAsset={() => setInitialFaultAssetId(null)}
          />
        );
      case 'transfers':
        return <TransfersPage />;
      case 'requests':
        return <RequestsPage />;
      case 'lifecycle':
        return <LifecyclePage />;
      case 'ewaste':
        return <EwastePage />;
      case 'timetable':
        return <TimetablePage />;
      case 'ai':
        return <AIAssistantPage />;
      case 'intelligence':
        return <IntelligenceHubPage />;
      case 'reports':
        return <ReportsPage />;
      case 'users':
        return <UsersPage />;
      case 'network':
        return <NetworkMonitorPage />;
      case 'audit':
        return <AuditLogsPage />;
      default:
        return (
          <DashboardPage
            onNavigate={(page) => setCurrentPage(page)}
            onOpenQRScanner={() => setIsQRScannerOpen(true)}
          />
        );
    }
  };

  return (
    <div className="neon-galaxy-shell min-h-screen flex flex-col">
      {/* Subtle Cosmic Star Particles Cursor Trail */}
      <GalaxyCursorTrail />

      {/* Floating Temporary Greeting Mascot for Interactive Selections */}
      <SelectionGreetingRobot />

      {/* Institutional Top Navbar */}
      <Navbar
        onOpenQRScanner={() => setIsQRScannerOpen(true)}
        onToggleMobileSidebar={() => setIsMobileSidebarOpen(prev => !prev)}
        onNavigate={(page) => setCurrentPage(page as PageId)}
      />

      {/* Main Body with Sticky Sidebar & Scrollable Content */}
      <div className="flex flex-1 relative z-10 items-start">
        
        {/* Role-Aware Sticky Sidebar */}
        <Sidebar
          currentPage={currentPage}
          onSelectPage={(p) => setCurrentPage(p)}
          isOpenMobile={isMobileSidebarOpen}
          onCloseMobile={() => setIsMobileSidebarOpen(false)}
        />

        {/* Dynamic Page Container */}
        <main className="flex-1 p-3 sm:p-4 lg:p-5 w-full max-w-[1750px] mx-auto relative z-10 min-w-0">
          <ErrorBoundary
            key={currentPage}
            scope="page"
            onReset={() => setCurrentPage('dashboard')}
          >
            {renderCurrentPage()}
          </ErrorBoundary>
        </main>

      </div>

      {/* Global QR Code Scanner Modal */}
      <QRScannerModal
        isOpen={isQRScannerOpen}
        initialToken={initialScanToken}
        onClose={() => {
          setIsQRScannerOpen(false);
          setInitialScanToken('');
        }}
        onAssetFound={(_assetId) => {
          setCurrentPage('inventory');
        }}
        onReportFault={(assetId) => {
          setInitialFaultAssetId(assetId);
          setCurrentPage('faults');
        }}
      />

    </div>
  );
};

export default App;
