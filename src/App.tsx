import React, { useState, useMemo, useEffect, useCallback } from 'react';
import type { Category, QuotaFilter, InstitutionTypeFilter, PredictionResult, StudentProfile, CounsellingAlertsFeed, AACCCCutoffsDataset, AACCCInstituteProfile, AACCCProfilesDataset } from './types';
import aacccProfilesFallback from './data/aaccc_pg_2026_profiles.json';
import { collegesData, getAllStates, getAllBranches } from './data/colleges';
import { findMatchingProfile } from './lib/profileMatcher';
import { predictCollegeChances } from './utils/predictor';
import { getCurrentStudent, clearCurrentStudent } from './data/mockStudents';
import { defaultCounsellingFeed, mergeCounsellingFeeds, manualNotices } from './data/counselling';
import { Navbar } from './components/Navbar';
import { HeroSection } from './components/HeroSection';
import { PredictorLockGate } from './components/PredictorLockGate';
import { PredictorForm } from './components/PredictorForm';
import { CollegeGrid } from './components/CollegeGrid';
import { CollegeDetailModal } from './components/CollegeDetailModal';
import { CounselingGuide } from './components/CounselingGuide';
import { StudentAuthModal } from './components/StudentAuthModal';
import { AdminPortal } from './components/AdminPortal';
import { AdminLoginModal } from './components/AdminLoginModal';
import { CounselorChatbot } from './components/CounselorChatbot';
import { LiveAlertTicker } from './components/LiveAlertTicker';
import { LiveCounsellingModal } from './components/LiveCounsellingModal';
import { CollegePortalModal } from './components/CollegePortalModal';
import { SetNewPasswordModal } from './components/SetNewPasswordModal';
import { StudentPreferenceListModal } from './components/StudentPreferenceListModal';
import { AddMissingCollegeModal } from './components/AddMissingCollegeModal';
import { Footer } from './components/Footer';
import { getLiveApprovedColleges, getLiveCollegeProfiles, supabase, fetchStudentPreferences, addStudentPreference } from './lib/supabase';
import type { College, StudentPreference } from './types';

export const App: React.FC = () => {
  // Student authentication profile state
  const [currentStudent, setCurrentStudent] = useState<StudentProfile | null>(() => getCurrentStudent());
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);

  // Admin Portal security state
  const [isAdminView, setIsAdminView] = useState(false);
  const [isAdminLoginOpen, setIsAdminLoginOpen] = useState(false);
  const [isAdminAuthenticated, setIsAdminAuthenticated] = useState(false);

  // Live Counselling Updates Feed & Alerts Modal
  const [counsellingFeed, setCounsellingFeed] = useState<CounsellingAlertsFeed>(defaultCounsellingFeed);
  const [isLiveAlertsOpen, setIsLiveAlertsOpen] = useState(false);

  // College Administrator Portal state
  const [isCollegePortalOpen, setIsCollegePortalOpen] = useState(false);
  const [approvedLiveColleges, setApprovedLiveColleges] = useState<Partial<College>[]>([]);

  // Password Recovery state
  const [isSetNewPasswordOpen, setIsSetNewPasswordOpen] = useState(false);

  // Student Preference List & Missing College Crowdsourcing state
  const [isPreferencesOpen, setIsPreferencesOpen] = useState(false);
  const [isAddMissingOpen, setIsAddMissingOpen] = useState(false);
  const [addMissingInitialName, setAddMissingInitialName] = useState('');
  const [studentPreferences, setStudentPreferences] = useState<StudentPreference[]>([]);

  const loadPreferences = async () => {
    if (!currentStudent) {
      setStudentPreferences([]);
      return;
    }
    try {
      const list = await fetchStudentPreferences(currentStudent.id);
      setStudentPreferences(list);
    } catch (err) {
      console.warn('Failed to load student preferences:', err);
    }
  };

  useEffect(() => {
    loadPreferences();
  }, [currentStudent?.id]);

  const handleAddToPreference = async (prediction: PredictionResult) => {
    if (!currentStudent) {
      setIsAuthModalOpen(true);
      return;
    }

    const collegeId = prediction.college.id;
    const exists = studentPreferences.some((p) => p.college_id === collegeId);
    if (exists) {
      setIsPreferencesOpen(true);
      return;
    }

    const defaultBranch = prediction.college.topBranches?.[0] || 'Kayachikitsa';
    await addStudentPreference({
      user_id: currentStudent.id,
      college_id: collegeId,
      college_code: prediction.college.ncism_code || prediction.college.id,
      college_name: prediction.college.name,
      state: prediction.college.state,
      quota_type: prediction.college.quota_type || prediction.college.quota,
      college_type: prediction.college.institutionType || prediction.college.college_type,
      branch: defaultBranch,
      priority_order: studentPreferences.length + 1,
      is_verified: true,
      notes: `${prediction.chance} chance (Closing #${prediction.closingRank})`,
    });

    await loadPreferences();
    setIsPreferencesOpen(true);
  };

  // Listen for Supabase PASSWORD_RECOVERY auth event
  useEffect(() => {
    const { data: { subscription } } = supabase.auth.onAuthStateChange((event) => {
      if (event === 'PASSWORD_RECOVERY') {
        setIsSetNewPasswordOpen(true);
      }
    });

    // Also check URL hash directly on initial mount (e.g. #access_token=...&type=recovery)
    const checkHashForRecovery = () => {
      const hash = window.location.hash;
      if (hash && (hash.includes('type=recovery') || (hash.includes('access_token=') && hash.includes('recovery')))) {
        setIsSetNewPasswordOpen(true);
      }
    };
    checkHashForRecovery();

    return () => {
      subscription?.unsubscribe();
    };
  }, []);

  const loadApprovedColleges = async () => {
    try {
      const list = await getLiveApprovedColleges();
      setApprovedLiveColleges(list);
    } catch {}
  };

  useEffect(() => {
    loadApprovedColleges();
  }, []);

  // Predictor state variables - Initialized from student profile when logged in
  const [rank, setRank] = useState<number | ''>(currentStudent?.aiapgetRank ?? 240);
  const [category, setCategory] = useState<Category>(currentStudent?.category ?? 'General');
  const [quotaFilter, setQuotaFilter] = useState<QuotaFilter>('All');
  const [institutionTypeFilter, setInstitutionTypeFilter] = useState<InstitutionTypeFilter>('All');
  const [stateFilter, setStateFilter] = useState<string>('All');
  const [branchFilter, setBranchFilter] = useState<string>('All');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [sortBy, setSortBy] = useState<'chance' | 'rank' | 'name'>('chance');
  const [noBondOnly, setNoBondOnly] = useState<boolean>(false);
  const [maxAnnualFee, setMaxAnnualFee] = useState<number | null>(null);
  const [stipendAvailableOnly, setStipendAvailableOnly] = useState<boolean>(false);

  // Modal states
  const [selectedCollege, setSelectedCollege] = useState<PredictionResult | null>(null);
  const [isGuideOpen, setIsGuideOpen] = useState(false);

  // States & Branches lists for filtering
  const availableStates = useMemo(() => getAllStates(), []);
  const availableBranches = useMemo(() => getAllBranches(), []);

  // Live AACCC 2025/2026 Cutoffs & Institute Profiles Datasets
  const [cutoffsDataset, setCutoffsDataset] = useState<AACCCCutoffsDataset | null>(null);
  const [collegeProfiles, setCollegeProfiles] = useState<AACCCInstituteProfile[]>(
    () => ((aacccProfilesFallback as unknown as AACCCProfilesDataset)?.profiles || [])
  );
  const [isRefreshingFeed, setIsRefreshingFeed] = useState(false);

  // Fetch dynamic counselling updates, manual notices, official AACCC cutoffs, and PG 2026 institute profiles
  const refreshFeed = useCallback(async () => {
    setIsRefreshingFeed(true);
    const cacheBuster = `?t=${Date.now()}`;
    const scrapedUrl = `${import.meta.env.BASE_URL}data/counselling_updates.json${cacheBuster}`;
    const manualUrl = `${import.meta.env.BASE_URL}data/manual_notices.json${cacheBuster}`;
    const cutoffsUrl = `${import.meta.env.BASE_URL}data/aaccc_2025_cutoffs.json${cacheBuster}`;
    const profilesUrl = `${import.meta.env.BASE_URL}data/aaccc_pg_2026_profiles.json${cacheBuster}`;

    try {
      const [scrapedData, manualData, cutoffsData, profilesJson, supabaseProfiles] = await Promise.all([
        fetch(scrapedUrl, { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).catch(() => null),
        fetch(manualUrl, { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).catch(() => null),
        fetch(cutoffsUrl, { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).catch(() => null),
        fetch(profilesUrl, { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).catch(() => null),
        getLiveCollegeProfiles().catch(() => []),
      ]);

      const liveManual = Array.isArray(manualData) && manualData.length > 0 
        ? manualData 
        : manualNotices;
      const targetScraped = (scrapedData && typeof scrapedData === 'object')
        ? (scrapedData as CounsellingAlertsFeed)
        : defaultCounsellingFeed;
      const merged = mergeCounsellingFeeds(targetScraped, liveManual);
      setCounsellingFeed(merged);

      if (cutoffsData && typeof cutoffsData === 'object' && Array.isArray((cutoffsData as AACCCCutoffsDataset).cutoffs)) {
        setCutoffsDataset(cutoffsData as AACCCCutoffsDataset);
      }

      const jsonProfiles = (profilesJson && typeof profilesJson === 'object' && Array.isArray((profilesJson as AACCCProfilesDataset).profiles))
        ? (profilesJson as AACCCProfilesDataset).profiles
        : [];
      if (supabaseProfiles.length > 0 || jsonProfiles.length > 0) {
        const mergedMap = new Map<string, AACCCInstituteProfile>();
        jsonProfiles.forEach((p) => mergedMap.set(p.institute_code, p));
        supabaseProfiles.forEach((p) => mergedMap.set(p.institute_code, p));
        setCollegeProfiles(Array.from(mergedMap.values()));
      }
    } catch {
      // Fall back gracefully to bundled defaultCounsellingFeed
    } finally {
      setIsRefreshingFeed(false);
    }
  }, []);

  useEffect(() => {
    refreshFeed();
  }, [refreshFeed]);

  // Re-fetch automatically whenever Live Alerts modal opens
  useEffect(() => {
    if (isLiveAlertsOpen) {
      refreshFeed();
    }
  }, [isLiveAlertsOpen, refreshFeed]);

  // Synchronize student session across tabs
  useEffect(() => {
    const handleStorageChange = (e: StorageEvent) => {
      if (e.key === 'vedabhyas_current_student') {
        const student = getCurrentStudent();
        setCurrentStudent(student);
        if (student) {
          setRank(student.aiapgetRank);
          setCategory(student.category);
        }
      }
    };
    window.addEventListener('storage', handleStorageChange);
    return () => window.removeEventListener('storage', handleStorageChange);
  }, []);

  // Merge verified approved colleges and official AACCC cutoffs into live list
  const allColleges = useMemo<College[]>(() => {
    const map = new Map<string, College>();
    collegesData.forEach((c) => map.set(c.id, { ...c }));

    // Apply official 2025 AACCC cutoff data when available
    if (cutoffsDataset?.college_summary) {
      Object.entries(cutoffsDataset.college_summary).forEach(([cid, summary]) => {
        if (map.has(cid)) {
          const existing = map.get(cid)!;
          const officialCats = summary.closing_ranks_by_category || {};
          const updatedCategoryClosingRanks = {
            ...existing.categoryClosingRanks,
            ...(officialCats.General ? { General: officialCats.General } : {}),
            ...(officialCats.OBC ? { OBC: officialCats.OBC } : {}),
            ...(officialCats.EWS ? { EWS: officialCats.EWS } : {}),
            ...(officialCats.SC ? { SC: officialCats.SC } : {}),
            ...(officialCats.ST ? { ST: officialCats.ST } : {}),
          };
          map.set(cid, {
            ...existing,
            closingRank: officialCats.General || existing.closingRank,
            categoryClosingRanks: updatedCategoryClosingRanks,
          });
        }
      });
    }

    if (approvedLiveColleges.length > 0) {
      approvedLiveColleges.forEach((ac) => {
        if (ac.id && map.has(ac.id)) {
          map.set(ac.id, { ...map.get(ac.id)!, ...ac, is_verified: true } as College);
        } else if (ac.id && ac.name) {
          map.set(ac.id, {
            ...ac,
            closingRank: ac.closingRank || 3500,
            categoryClosingRanks: ac.categoryClosingRanks || {
              General: 3500,
              OBC: 3900,
              EWS: 3700,
              SC: 5200,
              ST: 6500,
            },
            quota: ac.quota || 'AIQ',
            quota_type: ac.quota_type || 'State Quota',
            institutionType: ac.institutionType || 'Private',
            college_type: ac.college_type || 'Private',
            type: ac.type || 'Private Institute',
            topBranches: ac.topBranches || ac.branches || ['Kayachikitsa', 'Shalya Tantra'],
            is_verified: true,
          } as College);
        }
      });
    }

    // Link official AACCC PG 2026 Institute Profiles (Fee, Stipend, Bond, Hostel, Contact)
    if (collegeProfiles.length > 0) {
      map.forEach((col, cid) => {
        const matchedProfile = findMatchingProfile(col, collegeProfiles);
        if (matchedProfile) {
          map.set(cid, {
            ...col,
            institute_code: matchedProfile.institute_code || col.institute_code,
            website: matchedProfile.website || col.website,
            aaccc_profile: matchedProfile,
          });
        }
      });
    }

    return Array.from(map.values());
  }, [approvedLiveColleges, cutoffsDataset, collegeProfiles]);

  // Compute predictions only if student is authenticated
  const predictions = useMemo(() => {
    if (!currentStudent || !rank || rank <= 0) return [];
    
    const results = predictCollegeChances(
      allColleges,
      rank,
      category,
      quotaFilter,
      institutionTypeFilter,
      stateFilter,
      searchQuery,
      branchFilter,
      noBondOnly,
      maxAnnualFee,
      stipendAvailableOnly
    );

    // Custom sorting
    return [...results].sort((a, b) => {
      if (sortBy === 'rank') {
        return a.closingRank - b.closingRank;
      }
      if (sortBy === 'name') {
        return a.college.name.localeCompare(b.college.name);
      }
      return 0;
    });
  }, [currentStudent, allColleges, rank, category, quotaFilter, institutionTypeFilter, stateFilter, searchQuery, branchFilter, noBondOnly, maxAnnualFee, stipendAvailableOnly, sortBy]);

  const handlePredict = () => {
    const resultsElement = document.getElementById('results-section');
    if (resultsElement) {
      resultsElement.scrollIntoView({ behavior: 'smooth' });
    }
  };

  const handleStudentAuthSuccess = (student: StudentProfile) => {
    setCurrentStudent(student);
    setRank(student.aiapgetRank);
    setCategory(student.category);
  };

  const handleLogout = () => {
    clearCurrentStudent();
    setCurrentStudent(null);
  };

  // Open Admin View if authenticated, otherwise prompt for passcode
  const handleOpenAdmin = () => {
    if (isAdminAuthenticated) {
      setIsAdminView(true);
    } else {
      setIsAdminLoginOpen(true);
    }
  };

  // Support direct URL hash #admin or query param ?admin=true
  useEffect(() => {
    const handleUrlHash = () => {
      if (window.location.hash === '#admin' || window.location.search.includes('admin=true')) {
        handleOpenAdmin();
      }
    };
    handleUrlHash();
    window.addEventListener('hashchange', handleUrlHash);
    return () => window.removeEventListener('hashchange', handleUrlHash);
  }, [isAdminAuthenticated]);

  const handleAdminAuthSuccess = () => {
    setIsAdminAuthenticated(true);
    setIsAdminView(true);
  };

  // If Admin View is active and authenticated, render the Admin Portal
  if (isAdminView && isAdminAuthenticated) {
    return (
      <AdminPortal 
        onBackToPredictor={() => {
          setIsAdminView(false);
          loadApprovedColleges();
        }} 
      />
    );
  }

  return (
    <div className="min-h-screen w-full overflow-x-hidden bg-[#07090e] text-slate-100 flex flex-col relative selection:bg-emerald-500 selection:text-white">
      
      {/* Background Spatial Grid & Glowing Mesh */}
      <div className="fixed inset-0 pointer-events-none -z-20 overflow-hidden">
        <div className="absolute -top-[20%] left-[10%] w-[500px] h-[500px] bg-emerald-600/10 rounded-full blur-[140px]" />
        <div className="absolute top-[40%] -right-[10%] w-[600px] h-[600px] bg-teal-600/10 rounded-full blur-[160px]" />
        <div className="absolute -bottom-[10%] left-[25%] w-[550px] h-[550px] bg-amber-600/10 rounded-full blur-[150px]" />
      </div>

      {/* Branded Navbar */}
      <Navbar 
        onOpenGuide={() => setIsGuideOpen(true)}
        onOpenAuth={() => setIsAuthModalOpen(true)}
        onOpenAdminLogin={handleOpenAdmin}
        onOpenLiveAlerts={() => setIsLiveAlertsOpen(true)}
        onOpenCollegePortal={() => setIsCollegePortalOpen(true)}
        onOpenPreferences={() => setIsPreferencesOpen(true)}
        preferenceCount={studentPreferences.length}
        currentStudent={currentStudent}
        onLogout={handleLogout}
        activeAlertCount={counsellingFeed.updates.length}
      />

      {/* Top Breaking News Live Alerts Ticker */}
      <LiveAlertTicker 
        feed={counsellingFeed} 
        onOpenUpdates={() => setIsLiveAlertsOpen(true)} 
      />

      {/* Main Content Area */}
      <main className="flex-grow w-full overflow-x-hidden">
        
        {/* Student Welcome Banner if logged in */}
        {currentStudent && (
          <div className="max-w-4xl mx-auto px-4 sm:px-6 pt-4">
            <div className="p-3.5 rounded-2xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-between text-xs animate-fadeIn">
              <div className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse" />
                <span className="text-slate-300">
                  Logged in as <strong className="text-white">{currentStudent.fullName}</strong> ({currentStudent.bamsCollege.split(',')[0]})
                </span>
                <span className="hidden sm:inline text-slate-500">•</span>
                <span className="hidden sm:inline text-emerald-400 font-mono font-semibold">AIR #{currentStudent.aiapgetRank}</span>
              </div>
              <button
                onClick={() => setIsAuthModalOpen(true)}
                className="text-xs text-emerald-300 hover:underline font-semibold cursor-pointer"
              >
                Edit College & Prep Data
              </button>
            </div>
          </div>
        )}

        {/* Spatial Hero Section */}
        <HeroSection />

        {/* CONDITION: If student is NOT logged in, show the Lock Gate */}
        {!currentStudent ? (
          <PredictorLockGate 
            onOpenAuth={() => setIsAuthModalOpen(true)} 
            onOpenAdminLogin={handleOpenAdmin}
          />
        ) : (
          /* UNLOCKED: Full Interactive Glassmorphic Predictor Form & Results */
          <>
            <PredictorForm
              rank={rank}
              setRank={setRank}
              category={category}
              setCategory={setCategory}
              quotaFilter={quotaFilter}
              setQuotaFilter={setQuotaFilter}
              institutionTypeFilter={institutionTypeFilter}
              setInstitutionTypeFilter={setInstitutionTypeFilter}
              stateFilter={stateFilter}
              setStateFilter={setStateFilter}
              branchFilter={branchFilter}
              setBranchFilter={setBranchFilter}
              availableBranches={availableBranches}
              searchQuery={searchQuery}
              setSearchQuery={setSearchQuery}
              availableStates={availableStates}
              sortBy={sortBy}
              setSortBy={setSortBy}
              noBondOnly={noBondOnly}
              setNoBondOnly={setNoBondOnly}
              maxAnnualFee={maxAnnualFee}
              setMaxAnnualFee={setMaxAnnualFee}
              stipendAvailableOnly={stipendAvailableOnly}
              setStipendAvailableOnly={setStipendAvailableOnly}
              onPredict={handlePredict}
            />

            <div id="results-section">
              <CollegeGrid
                predictions={predictions}
                onSelectCollege={(p) => setSelectedCollege(p)}
                userRank={rank}
                category={category}
                onAddToPreference={handleAddToPreference}
                preferenceCollegeIds={studentPreferences.map((p) => p.college_id).filter(Boolean) as string[]}
                onOpenAddMissing={() => {
                  setAddMissingInitialName('');
                  setIsAddMissingOpen(true);
                }}
              />
            </div>
          </>
        )}

      </main>

      {/* Live AIAPGET 2026 Counselling Alerts & Portal Updates Drawer / Modal */}
      <LiveCounsellingModal
        isOpen={isLiveAlertsOpen}
        onClose={() => setIsLiveAlertsOpen(false)}
        feed={counsellingFeed}
        onRefresh={refreshFeed}
        isRefreshing={isRefreshingFeed}
      />

      {/* Student Registration / Login Modal */}
      <StudentAuthModal
        isOpen={isAuthModalOpen}
        onClose={() => setIsAuthModalOpen(false)}
        onSuccess={handleStudentAuthSuccess}
        existingStudent={currentStudent}
        defaultMode={currentStudent ? 'register' : 'login'}
      />

      {/* College Administrator Portal Modal */}
      <CollegePortalModal
        isOpen={isCollegePortalOpen}
        onClose={() => setIsCollegePortalOpen(false)}
        onSubmissionSuccess={loadApprovedColleges}
      />

      {/* Student Preference List Modal */}
      <StudentPreferenceListModal
        isOpen={isPreferencesOpen}
        onClose={() => setIsPreferencesOpen(false)}
        currentStudent={currentStudent}
        liveColleges={allColleges}
        onOpenAddMissing={(initialName?: string) => {
          setAddMissingInitialName(initialName || '');
          setIsAddMissingOpen(true);
        }}
        onOpenAuth={() => setIsAuthModalOpen(true)}
        onPreferencesUpdated={loadPreferences}
      />

      {/* Add Missing College Modal (Crowdsourced Verification) */}
      <AddMissingCollegeModal
        isOpen={isAddMissingOpen}
        onClose={() => {
          setIsAddMissingOpen(false);
          setAddMissingInitialName('');
        }}
        currentStudent={currentStudent}
        initialCollegeName={addMissingInitialName}
        onSuccess={() => {
          loadPreferences();
          loadApprovedColleges();
        }}
        onOpenAuth={() => setIsAuthModalOpen(true)}
      />

      {/* Password Recovery: Set New Password Modal */}
      <SetNewPasswordModal
        isOpen={isSetNewPasswordOpen}
        onClose={() => {
          setIsSetNewPasswordOpen(false);
          // Clean recovery hash if present
          if (window.location.hash.includes('type=recovery')) {
            history.replaceState(null, '', window.location.pathname);
          }
        }}
        onSuccess={() => {
          setIsSetNewPasswordOpen(false);
          // If student profile is saved or user is authenticated, refresh state
          const student = getCurrentStudent();
          if (student) setCurrentStudent(student);
          loadApprovedColleges();
        }}
      />

      {/* Restricted Admin Passcode Login Modal */}
      <AdminLoginModal
        isOpen={isAdminLoginOpen}
        onClose={() => setIsAdminLoginOpen(false)}
        onSuccess={handleAdminAuthSuccess}
      />

      {/* Institutional Profile Detail Modal */}
      <CollegeDetailModal
        prediction={selectedCollege}
        onClose={() => setSelectedCollege(null)}
      />

      {/* AACCC Counseling Guide & Checklist Drawer */}
      <CounselingGuide
        isOpen={isGuideOpen}
        onClose={() => setIsGuideOpen(false)}
      />

      {/* Vedabhyas Footer with Discreet Staff Access */}
      <Footer 
        onOpenGuide={() => setIsGuideOpen(true)}
        onOpenAdminLogin={handleOpenAdmin}
        cutoffsMetadata={cutoffsDataset?.metadata}
      />

      {/* Floating 24/7 AI Counselor Chatbot & WhatsApp Helpline Widget */}
      <CounselorChatbot 
        currentStudent={currentStudent}
        preferences={studentPreferences}
        feed={counsellingFeed}
      />

    </div>
  );
};

export default App;
