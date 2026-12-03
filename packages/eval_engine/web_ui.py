# -*- coding: utf-8 -*-
"""
Web UI Templates for prog_eval_nhan
Design language: adapted from D:/project/adapt-learning (Royal Navy #1F2537, Copper #B4703E,
Off-White #F5F6F8 canvas, pure White #FFFFFF cards, 1px #E4E7EC borders, Be Vietnam Pro + JetBrains Mono).
"""

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="app-id" content="prog_eval_agent">
  <title>Hệ thống Đánh giá Năng lực Lập trình với AI Tác tử | NCS Nguyễn Trọng Nhân</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap">
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.13/codemirror.min.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.13/theme/eclipse.min.css">
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
  <script src="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.13/codemirror.min.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.13/mode/python/python.min.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.13/mode/clike/clike.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"></script>
  <style>
    :root {
      --primary: #1F2537; --primary-600: #181D2C; --primary-50: #F1F3F7;
      --copper: #B4703E; --copper-50: #FBF4EE;
      --ink: #171B26; --muted: #5D6575; --line: #E4E7EC; --line-2: #EFF1F4;
      --bg: #F5F6F8; --card: #FFFFFF;
      --green: #1E7B52; --green-50: #E6F4EC;
      --amber: #9A5A06; --amber-50: #FFF4E0;
      --red: #D0372D; --red-50: #FDEDEC;
    }
    body { font-family: 'Be Vietnam Pro', system-ui, -apple-system, 'Segoe UI', sans-serif; background: var(--bg); color: var(--ink); -webkit-font-smoothing: antialiased; }
    .font-mono, code, pre { font-family: 'JetBrains Mono', 'Consolas', monospace; }
    .CodeMirror { height: 380px; font-size: 13.5px; font-family: 'JetBrains Mono', 'Consolas', monospace; border: 1.5px solid var(--line); border-radius: 10px; background: #FAFBFC; }
    @media (max-width: 640px) { .CodeMirror { height: 280px; font-size: 12.5px; } }
    .CodeMirror-gutters { background: #F1F3F7; border-right: 1px solid var(--line); }
    .no-scrollbar::-webkit-scrollbar { display: none; }
    .no-scrollbar { -ms-overflow-style: none; scrollbar-width: none; }
    .card { background: var(--card); border: 1px solid var(--line); border-radius: 14px; box-shadow: 0 1px 2px rgba(16,24,40,.04), 0 1px 3px rgba(16,24,40,.05); }
    .btn-primary { background: var(--primary); color: #fff; border: 1.5px solid var(--primary); border-radius: 10px; font-weight: 600; transition: background .15s, transform .1s; cursor: pointer; }
    .btn-primary:hover { background: var(--primary-600); }
    .btn-soft { background: #fff; color: var(--ink); border: 1.5px solid var(--line); border-radius: 10px; font-weight: 600; transition: border-color .15s, background .15s; cursor: pointer; }
    .btn-soft:hover { background: var(--primary-50); border-color: #CBD5E1; }
    .tab-pill { padding: 6px 10px; border-radius: 8px; font-size: 12px; font-weight: 600; color: var(--muted); transition: all .15s; cursor: pointer; }
    .tab-pill.active { background: var(--primary); color: #fff; }
    .tab-pill:not(.active):hover { background: var(--primary-50); color: var(--ink); }
    .nav-item { display: flex; align-items: center; gap: 10px; width: 100%; padding: 9px 12px; border-radius: 10px; font-size: 13px; font-weight: 600; color: var(--muted); transition: all .15s; text-align: left; cursor: pointer; }
    .nav-item:hover { background: var(--primary-50); color: var(--ink); }
    .nav-item.active { background: var(--primary); color: #fff; }
    .sidebar-collapsed { display: none !important; }
  </style>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
</head>
<body class="min-h-screen flex flex-col">

  <!-- Top Navbar -->
  <header class="bg-white border-b border-[#E4E7EC] px-3 sm:px-6 py-2.5 sm:py-3 flex flex-wrap items-center justify-between gap-2 sm:gap-3 sticky top-0 z-40">
    <div class="flex items-center gap-2.5 sm:gap-3 min-w-0">
      <button type="button" onclick="toggleStudentSidebar()" title="Đóng / mở menu" class="w-9 h-9 rounded-lg border border-[#E4E7EC] bg-[#F5F6F8] hover:bg-[#DFE3EB] text-[#1F2537] flex items-center justify-center flex-shrink-0 transition cursor-pointer">
        <i class="fa-solid fa-bars text-sm"></i>
      </button>
      <div class="w-9 h-9 sm:w-10 sm:h-10 rounded-xl bg-[#1F2537] text-white flex items-center justify-center font-bold text-sm sm:text-base shadow-sm flex-shrink-0">
        <i class="fa-solid fa-code"></i>
      </div>
      <div class="min-w-0">
        <h1 class="text-[14px] sm:text-[15px] font-bold text-[#171B26] tracking-tight truncate">Đánh giá Năng lực Lập trình với AI Tác tử</h1>
        <p class="hidden sm:block text-xs text-[#5D6575]">ĐH Sư phạm – ĐH Đà Nẵng • Khung Rubric PROG-COMP-AI-SPTH-2026</p>
      </div>
    </div>

    <!-- Live Telemetry HUD -->
    <div id="telemetryHud" class="hidden xl:flex items-center gap-2 bg-[#F5F6F8] px-3 py-1.5 rounded-xl border border-[#E4E7EC] text-xs">
      <div class="flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-white border border-[#E4E7EC]">
        <span class="text-[#5D6575]">Tự gõ:</span>
        <strong id="hudSelfEdit" class="text-[#1E7B52] font-mono">—</strong>
      </div>
      <div class="flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-white border border-[#E4E7EC]">
        <span class="text-[#5D6575]">Tương đồng AI:</span>
        <strong id="hudAiSim" class="text-[#171B26] font-mono">0%</strong>
      </div>
      <div id="hudAffectBadge" class="flex items-center gap-1.5 px-2.5 py-0.5 rounded-md bg-[#E6F4EC] text-[#1E7B52] font-semibold">
        <i class="fa-solid fa-brain"></i>
        <span id="hudAffectText">Tập trung (Flow)</span>
      </div>
      <div class="flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-white border border-[#E4E7EC] text-[#5D6575]">
        <i class="fa-solid fa-stopwatch text-[#1F2537]"></i>
        <span id="hudDebugTimer" class="font-mono text-[#171B26]">00:00</span>
      </div>
    </div>

    <!-- Right Controls -->
    <div class="flex flex-wrap items-center gap-2">
      <button id="aiAssistantBtn" onclick="openAiAssistantModal()" class="hidden px-2.5 sm:px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#FBF4EE] text-[#93562C] border border-[#EBD5C3] hover:bg-[#F5E6D8] transition flex items-center gap-1.5">
        <i class="fa-solid fa-robot"></i> <span class="hidden sm:inline">Hỏi </span>AI Socratic
      </button>
      <div class="bg-[#F5F6F8] rounded-lg px-2.5 sm:px-3 py-1.5 flex items-center gap-1.5 border border-[#E4E7EC] text-xs max-w-[180px] sm:max-w-none truncate">
        <i class="fa-solid fa-user-graduate text-[#1F2537]"></i>
        <span class="truncate"><strong id="studentName"></strong> <span class="hidden sm:inline text-[#5D6575]">(<span id="studentId"></span>)</span></span>
      </div>
      <a id="teacherLink" href="/teacher" class="hidden btn-soft px-2.5 sm:px-3 py-1.5 text-xs flex items-center gap-1.5">
        <i class="fa-solid fa-chalkboard-user text-[#B4703E]"></i> <span class="hidden sm:inline">Cổng Giảng viên</span>
      </a>
      <button onclick="logout()" class="px-2.5 sm:px-3 py-1.5 rounded-lg text-xs font-semibold text-[#D0372D] bg-[#FDEDEC] border border-[#F8CECB] hover:bg-[#FADBD8] transition flex items-center gap-1.5">
        <i class="fa-solid fa-right-from-bracket"></i> <span class="hidden sm:inline">Đăng xuất</span>
      </button>
    </div>
  </header>

  <!-- APP SHELL: LEFT SIDEBAR + MAIN WORKSPACE (adapt-learning style) -->
  <div class="flex-1 flex flex-col lg:flex-row max-w-[1600px] w-full mx-auto">
    <aside id="studentSidebar" class="w-full lg:w-60 bg-white border-b lg:border-b-0 lg:border-r border-[#E4E7EC] p-2.5 sm:p-3.5 flex lg:flex-col gap-1.5 overflow-x-auto no-scrollbar flex-shrink-0">
      <div class="hidden lg:block px-3 py-1 text-[10.5px] font-bold text-[#98A0AE] uppercase tracking-wider">Học tập</div>
      <button type="button" onclick="switchStudentMenu('home')" data-menu="home" class="nav-item active whitespace-nowrap w-auto lg:w-full"><i class="fa-solid fa-house w-4"></i> Tổng quan</button>
      <button type="button" onclick="switchStudentMenu('ide')" data-menu="ide" class="nav-item whitespace-nowrap w-auto lg:w-full"><i class="fa-solid fa-code w-4"></i> Thực hành Web IDE</button>
      <div class="hidden lg:block px-3 pt-3 pb-1 text-[10.5px] font-bold text-[#98A0AE] uppercase tracking-wider">Năng lực &amp; Luyện tập</div>
      <button type="button" onclick="switchStudentMenu('skills')" data-menu="skills" class="nav-item whitespace-nowrap w-auto lg:w-full"><i class="fa-solid fa-layer-group w-4"></i> Kỹ năng &amp; Hành vi</button>
      <div class="hidden lg:block px-3 pt-3 pb-1 text-[10.5px] font-bold text-[#98A0AE] uppercase tracking-wider">Nghiên cứu &amp; Hồ sơ</div>
      <button type="button" onclick="switchStudentMenu('survey')" data-menu="survey" class="nav-item whitespace-nowrap w-auto lg:w-full"><i class="fa-solid fa-clipboard-list w-4"></i> Phiếu Tự đánh giá</button>
      <button type="button" onclick="switchStudentMenu('profile')" data-menu="profile" class="nav-item whitespace-nowrap w-auto lg:w-full"><i class="fa-solid fa-id-card w-4"></i> Hồ sơ 6D</button>
    </aside>

    <div class="flex-1 min-w-0">
      <!-- VIEW 1: OVERVIEW DASHBOARD -->
      <section id="studentHomeView" class="p-5 space-y-5">
        <div class="card p-6 flex flex-wrap items-center justify-between gap-4 bg-white">
          <div>
            <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#FBF4EE] text-[#B4703E] border border-[#EBD5C3]">KHÔNG GIAN HỌC TẬP &amp; THỰC NGHIỆM</span>
            <h2 class="text-xl font-bold text-[#171B26] mt-2">Xin chào, <span id="homeWelcomeName">bạn</span></h2>
            <p class="text-xs text-[#5D6575] mt-1">Chọn một bài toán bên dưới để mở trình soạn thảo đa ngôn ngữ (Python / C++ / Java), thiết kế test biên và nhận phản hồi từ hệ thống.</p>
          </div>
          <div class="flex flex-wrap gap-2">
            <button onclick="switchStudentMenu('ide')" class="btn-primary px-4 py-2.5 text-xs flex items-center gap-2"><i class="fa-solid fa-code"></i> Vào Web IDE Thực hành</button>
            <a href="/api/student/my-report.pdf" target="_blank" class="btn-soft px-4 py-2.5 text-xs flex items-center gap-2 text-[#D0372D] font-semibold"><i class="fa-solid fa-file-pdf"></i> Báo cáo PDF 6D</a>
            <button onclick="switchStudentMenu('survey')" class="btn-soft px-4 py-2.5 text-xs flex items-center gap-2"><i class="fa-solid fa-clipboard-list text-[#B4703E]"></i> Phiếu Khảo sát T0–T2</button>
          </div>
        </div>

        <div class="grid grid-cols-2 md:grid-cols-4 gap-3.5">
          <div class="card p-4"><span class="text-xs text-[#5D6575] font-medium">Lượt đã nộp</span><p id="homeStatSubs" class="text-2xl font-bold text-[#171B26] mt-1">0</p></div>
          <div class="card p-4"><span class="text-xs text-[#5D6575] font-medium">Điểm hành vi (30 ngày)</span><p id="homeStatBh" class="text-2xl font-bold text-[#1E7B52] mt-1">—</p></div>
          <div class="card p-4"><span class="text-xs text-[#5D6575] font-medium">Kỹ năng đã luyện</span><p id="homeStatSkills" class="text-2xl font-bold text-[#1F2537] mt-1">0</p></div>
          <div class="card p-4"><span class="text-xs text-[#5D6575] font-medium">Ôn tập đến hạn</span><p id="homeStatDue" class="text-2xl font-bold text-[#9A5A06] mt-1">0</p></div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div class="lg:col-span-8 card p-5 space-y-3">
            <div class="flex items-center justify-between">
              <h3 class="text-sm font-bold text-[#171B26]">Danh sách Bài toán Lập trình</h3>
              <span class="text-xs text-[#5D6575]">Chuẩn PROG-COMP-AI-SPTH-2026</span>
            </div>
            <div id="homeTasksGrid" class="grid grid-cols-1 md:grid-cols-2 gap-3"></div>
          </div>

          <div class="lg:col-span-4 space-y-4">
            <div class="card p-5 space-y-2.5">
              <h3 class="text-sm font-bold text-[#171B26] flex items-center gap-2"><i class="fa-solid fa-clipboard-check text-[#B4703E]"></i>Nhiệm vụ Giảng viên Giao</h3>
              <div id="homeAssignmentsBox" class="space-y-2 text-xs text-[#5D6575]">Chưa có nhiệm vụ thích ứng nào.</div>
            </div>
            <div class="card p-5 space-y-2.5">
              <h3 class="text-sm font-bold text-[#171B26]">Gợi ý Tiếp theo</h3>
              <div id="homeRecommendedBox" class="text-xs text-[#5D6575]">Đang tải gợi ý...</div>
            </div>
            <div class="card p-5 space-y-2.5">
              <h3 class="text-sm font-bold text-[#171B26]">Lịch sử Nộp bài Gần đây</h3>
              <div id="homeRecentSubs" class="space-y-2 text-xs text-[#5D6575]">Chưa có lượt nộp bài nào.</div>
            </div>
          </div>
        </div>
      </section>

      <!-- VIEW 2: WEB IDE WORKSPACE -->
      <main id="ideWorkspaceView" class="hidden grid grid-cols-12 gap-4 p-4">
        <div class="col-span-12 lg:col-span-5 flex flex-col gap-3.5 lg:max-h-[calc(100vh-5.5rem)] lg:overflow-y-auto pr-0.5">
          <div class="card p-4">
            <label class="block text-[11px] font-bold text-[#5D6575] uppercase tracking-wider mb-1.5">Bài toán Lập trình</label>
            <select id="taskSelect" onchange="loadTask(this.value)" class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-3 py-2 text-sm text-[#171B26] font-semibold focus:outline-none focus:border-[#1F2537]"></select>
          </div>

          <div class="card p-5 flex-1 flex flex-col">
            <div class="flex items-center justify-between mb-2.5">
              <span id="taskCategory" class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#F1F3F7] text-[#1F2537]">Thuật toán</span>
              <span id="taskDifficulty" class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#FFF4E0] text-[#9A5A06]">Medium</span>
            </div>
            <h2 id="taskTitle" class="text-lg font-bold text-[#171B26] mb-3">Tìm kiếm trong mảng xoay vòng</h2>

            <div class="text-[#353B48] text-[13.5px] space-y-3 leading-relaxed border-t border-[#EFF1F4] pt-3">
              <div id="taskDesc" class="space-y-2">Đang tải...</div>
              <div class="bg-[#F5F6F8] rounded-xl p-3.5 border border-[#E4E7EC] text-xs space-y-2">
                <div><p class="font-semibold text-[#5D6575] mb-0.5"><i class="fa-solid fa-arrow-right-to-bracket text-[#1F2537] mr-1"></i> Đầu vào:</p><p id="taskInputFmt" class="font-mono text-[#171B26]"></p></div>
                <div><p class="font-semibold text-[#5D6575] mb-0.5"><i class="fa-solid fa-arrow-right-from-bracket text-[#1E7B52] mr-1"></i> Đầu ra:</p><p id="taskOutputFmt" class="font-mono text-[#171B26]"></p></div>
                <div><p class="font-semibold text-[#5D6575] mb-0.5"><i class="fa-solid fa-shield-halved text-[#B4703E] mr-1"></i> Ràng buộc:</p><p id="taskConstraints" class="font-mono text-[#171B26]"></p></div>
              </div>
            </div>

            <div class="mt-4 border-t border-[#EFF1F4] pt-3">
              <h3 class="text-xs font-bold text-[#9A5A06] uppercase tracking-wider mb-2 flex items-center gap-1.5">
                <i class="fa-solid fa-lightbulb"></i> Gợi ý Kiểm thử Biên (Edge Cases)
              </h3>
              <ul id="edgeHintsList" class="space-y-1.5 text-xs text-[#353B48] list-disc list-inside"></ul>
            </div>
          </div>
        </div>

    <!-- RIGHT COLUMN: Code Editor, Edge Builder & Results (7 cols) -->
    <div class="col-span-12 lg:col-span-7 flex flex-col gap-3.5 lg:max-h-[calc(100vh-5.5rem)] lg:overflow-y-auto pl-0.5">

      <div class="card p-4 flex flex-col">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-2.5">
          <div class="flex items-center gap-2">
            <span class="text-xs font-bold text-[#171B26] flex items-center gap-1.5">
              <i class="fa-solid fa-code text-[#1F2537] text-sm"></i> Web IDE Đa Ngôn Ngữ
            </span>
            <select id="langSelect" onchange="changeLanguage(this.value)" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2 py-0.5 text-[11px] font-semibold text-[#171B26]">
              <option value="python">Python 3.11</option>
              <option value="cpp">C++ (C++17)</option>
              <option value="java">Java (JDK 17)</option>
            </select>
            <span class="text-[11px] text-[#5D6575] bg-[#F5F6F8] border border-[#E4E7EC] px-2 py-0.5 rounded-md">Tự gõ: <strong id="selfEditRatio">—</strong></span>
            <span id="tracingStatusBadge" class="hidden text-[11px] bg-[#E6F4EC] text-[#1E7B52] px-2 py-0.5 rounded-md font-bold">
              <i class="fa-solid fa-certificate"></i> Tracing Đạt
            </span>
          </div>
          <div class="flex items-center gap-3">
            <button onclick="triggerTracingModalManual()" class="text-xs font-semibold text-[#1F2537] hover:underline flex items-center gap-1">
              <i class="fa-solid fa-list-check"></i> Thử thách Tracing
            </button>
            <button onclick="resetBoilerplate()" class="text-xs text-[#5D6575] hover:text-[#171B26] flex items-center gap-1">
              <i class="fa-solid fa-rotate-left"></i> Khôi phục mã mẫu
            </button>
          </div>
        </div>

        <textarea id="codeEditor"></textarea>

        <details id="pedagogyExpBox" class="mt-2.5 bg-[#F5F6F8] border border-[#E4E7EC] rounded-xl px-3.5 py-2">
          <summary class="text-xs font-semibold text-[#1F2537] cursor-pointer select-none flex flex-wrap items-center justify-between gap-2">
            <span><i class="fa-solid fa-chalkboard-user text-[#B4703E] mr-1.5"></i>Mã giả &amp; Diễn giải Sư phạm (tùy chọn – cộng điểm D2)</span>
            <span class="text-[11px] font-normal text-[#5D6575]">Trình bày ý tưởng, độ phức tạp &amp; cách giảng giải</span>
          </summary>
          <textarea id="pedagogicalExplanation" rows="3" maxlength="2000" placeholder="Ví dụ: Em dùng tìm kiếm nhị phân trên mảng xoay vòng. Độ phức tạp thời gian O(log N), không gian O(1). Khi dạy học sinh THPT, em minh họa bằng..." class="mt-2 w-full bg-white border border-[#E4E7EC] rounded-lg px-3 py-2 text-xs text-[#171B26] focus:outline-none focus:border-[#1F2537]"></textarea>
        </details>

        <div class="mt-3 flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-[#EFF1F4]">
          <div class="flex flex-wrap items-center gap-2 w-full sm:w-auto">
            <button onclick="runSandbox()" class="btn-soft px-3.5 py-2 text-xs flex-1 sm:flex-initial justify-center flex items-center gap-1.5">
              <i class="fa-solid fa-play text-[#1F2537]"></i> Chạy Thử Sandbox
            </button>
            <button onclick="runSandboxOnlyEdges()" class="btn-soft px-3.5 py-2 text-xs flex-1 sm:flex-initial justify-center flex items-center gap-1.5 text-[#9A5A06]">
              <i class="fa-solid fa-bolt"></i> Chạy Riêng Test Biên
            </button>
          </div>
          <button onclick="submitSolution()" class="w-full sm:w-auto justify-center px-5 py-2 rounded-[10px] text-xs font-bold bg-[#1E7B52] hover:bg-[#176140] text-white transition flex items-center gap-2 shadow-sm">
            <i class="fa-solid fa-cloud-arrow-up"></i> Nộp Bài Đánh Giá Toàn Diện
          </button>
        </div>
      </div>

      <!-- CUSTOM EDGE TEST CASE BUILDER -->
      <div class="card p-4">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div class="flex items-center gap-2.5">
            <div class="w-8 h-8 rounded-lg bg-[#FFF4E0] text-[#9A5A06] flex items-center justify-center text-sm">
              <i class="fa-solid fa-vial-circle-check"></i>
            </div>
            <div>
              <h3 class="text-xs font-bold text-[#171B26] uppercase tracking-wider">Bộ Test Biên Tự Tạo (Custom Edge Tests)</h3>
              <p class="text-[11px] text-[#5D6575]">Chuẩn sư phạm: Thiết kế tối thiểu 2 test biên độc lập</p>
            </div>
          </div>
          <div id="edgeCountBadge" class="px-3 py-1 rounded-full text-xs font-bold bg-[#FDEDEC] text-[#D0372D] flex items-center gap-1.5">
            <i class="fa-solid fa-triangle-exclamation"></i> Test Biên Đã Tạo: <span id="edgeCountNum">0</span>/2
          </div>
        </div>

        <div class="bg-[#F5F6F8] rounded-xl p-3 border border-[#E4E7EC] mb-3 space-y-2">
          <div class="grid grid-cols-1 md:grid-cols-12 gap-2 text-xs">
            <div class="md:col-span-6">
              <label class="block text-[#5D6575] font-semibold mb-0.5">Đầu vào (kiểu thi đấu hoặc JSON):</label>
              <div id="edgeInputHint" class="text-[10.5px] text-[#B4703E] mb-1">Dòng 1: dãy nums (vd: 1 2 3 4 5) • Dòng 2: target (vd: 4)</div>
              <textarea id="edgeInput" rows="2" placeholder="1 2 3 4 5&#10;4" class="w-full bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 text-[#171B26] font-mono text-xs focus:outline-none focus:border-[#1F2537]"></textarea>
            </div>
            <div class="md:col-span-3">
              <label class="block text-[#5D6575] font-semibold mb-1">Kết quả mong đợi:</label>
              <input type="text" id="edgeExpected" placeholder="-1" class="w-full bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 text-[#171B26] font-mono text-xs focus:outline-none focus:border-[#1F2537]">
            </div>
            <div class="md:col-span-3">
              <label class="block text-[#5D6575] font-semibold mb-1">Mô tả biên:</label>
              <input type="text" id="edgeDesc" placeholder="Mảng rỗng" class="w-full bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 text-[#171B26] text-xs focus:outline-none focus:border-[#1F2537]">
            </div>
          </div>
          <div class="flex justify-end">
            <button onclick="addCustomEdgeTest()" class="btn-primary px-3.5 py-1.5 text-xs flex items-center gap-1.5">
              <i class="fa-solid fa-plus"></i> Thêm Test Biên
            </button>
          </div>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs border-collapse">
            <thead>
              <tr class="border-b border-[#E4E7EC] text-[#5D6575] text-[11px]">
                <th class="py-1.5 px-2">#</th><th class="py-1.5 px-2">Đầu vào</th><th class="py-1.5 px-2">Mong đợi</th><th class="py-1.5 px-2">Đặc tính biên</th><th class="py-1.5 px-2 text-right">Xóa</th>
              </tr>
            </thead>
            <tbody id="edgeTestsTableBody">
              <tr><td colspan="5" class="py-3 text-center text-[#98A0AE] italic">Chưa có test case biên nào. Hãy thêm ở trên để đáp ứng chuẩn sư phạm.</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Execution Results Console -->
      <div id="resultsCard" class="card p-4 hidden">
        <div class="flex items-center justify-between mb-2.5">
          <h3 class="text-xs font-bold text-[#171B26] uppercase tracking-wider flex items-center gap-2">
            <i class="fa-solid fa-terminal text-[#1F2537]"></i> Kết Quả Thực Thi Sandbox
          </h3>
          <div id="metricsBadge" class="text-[11px] text-[#5D6575]"></div>
        </div>
        <div id="stdResultsBox" class="space-y-1.5 mb-3"></div>
        <div id="edgeResultsBox" class="space-y-1.5"></div>
      </div>
    </div>
      </main>

      <!-- VIEW 3: SKILLS & BEHAVIOR -->
      <section id="studentSkillsView" class="hidden p-5 space-y-5">
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div class="card p-5 space-y-3">
            <div class="flex items-center justify-between">
              <h3 class="text-sm font-bold text-[#171B26]">Hồ sơ Hành vi Lập trình (30 ngày)</h3>
              <span id="bhAvgBadge" class="px-2.5 py-0.5 rounded-full text-xs font-bold bg-[#F1F3F7] text-[#1F2537]">—</span>
            </div>
            <div id="studentBehaviorList" class="space-y-2.5 text-xs"></div>
          </div>
          <div class="card p-5 space-y-3">
            <h3 class="text-sm font-bold text-[#171B26]">Bản đồ Kỹ năng &amp; Ôn tập Leitner</h3>
            <div id="studentSkillsList" class="space-y-2 text-xs"></div>
            <div id="studentNextRec" class="hidden p-3 rounded-xl bg-[#FBF4EE] border border-[#EBD5C3] text-xs"></div>
          </div>
        </div>
      </section>

      <!-- VIEW 4: 3-WAVE SURVEY -->
      <section id="studentSurveyView" class="hidden p-5 max-w-4xl">
        <div class="card p-5 space-y-3">
          <div class="flex items-center justify-between">
            <h3 class="text-sm font-bold text-[#171B26]">Phiếu Tự đánh giá Thực nghiệm</h3>
            <select id="surveyWaveSelect" onchange="loadStudentSurvey(this.value)" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1 text-xs font-semibold">
              <option value="T0">T0 · Đầu thực nghiệm</option>
              <option value="T1">T1 · Giữa thực nghiệm</option>
              <option value="T2">T2 · Cuối thực nghiệm</option>
            </select>
          </div>
          <p id="surveyWaveDesc" class="text-xs text-[#5D6575]"></p>
          <div id="surveyItemsBox" class="space-y-3 text-xs"></div>
          <div class="flex items-center justify-between pt-2 border-t border-[#EFF1F4]">
            <span id="surveyStatusMsg" class="text-xs font-semibold text-[#1E7B52]"></span>
            <button type="button" onclick="submitStudentSurvey()" class="btn-primary px-4 py-2 text-xs">Nộp phiếu khảo sát</button>
          </div>
        </div>
      </section>

      <!-- VIEW 5: 6D PROFILE -->
      <section id="studentProfileView" class="hidden p-5 max-w-3xl">
        <div class="card p-5 space-y-3 text-xs">
          <h3 class="text-sm font-bold text-[#171B26]">Thông tin Tự khai Mô hình Người học (6D)</h3>
          <div><label class="block font-semibold mb-1">Mục tiêu chính</label>
            <select id="profGoal" class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-3 py-2">
              <option value="mastery">Làm chủ tư duy thuật toán &amp; O(n)</option>
              <option value="teaching">Nâng cao năng lực sư phạm dạy Tin học</option>
              <option value="exam">Hoàn thành xuất sắc học phần</option>
              <option value="ai_skill">Ứng dụng AI có trách nhiệm</option>
            </select>
          </div>
          <div class="grid grid-cols-2 gap-2.5">
            <div><label class="block font-semibold mb-1">Nhịp độ học</label>
              <select id="profPace" class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-3 py-2">
                <option value="slow">Chậm mà chắc</option><option value="normal">Vừa phải</option><option value="fast">Nhanh, thử thách</option>
              </select>
            </div>
            <div><label class="block font-semibold mb-1">Khi gặp lỗi khó</label>
              <select id="profStuck" class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-3 py-2">
                <option value="trace">Tự truy vết biến</option><option value="edge">Thử lại với test nhỏ</option><option value="ai">Hỏi gợi ý Socratic</option><option value="ask">Hỏi giảng viên/bạn</option>
              </select>
            </div>
          </div>
          <div class="grid grid-cols-2 gap-2.5">
            <div><label class="block font-semibold mb-1">Phút luyện tập / ngày</label><input id="profMinutes" type="number" min="10" max="240" value="45" class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-3 py-2"></div>
            <div><label class="block font-semibold mb-1">Mức độ hứng thú (1–5)</label><input id="profMotivation" type="number" min="1" max="5" value="4" class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-3 py-2"></div>
          </div>
          <div><label class="block font-semibold mb-1">Ghi chú thêm</label><input id="profNote" type="text" maxlength="300" placeholder="Ví dụ: Em hay nhầm điều kiện biên vòng lặp..." class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-3 py-2"></div>
          <div class="flex items-center justify-between pt-2">
            <span id="profSaveMsg" class="text-xs font-semibold text-[#1E7B52]"></span>
            <button type="button" onclick="saveStudentProfile()" class="btn-primary px-4 py-2 text-xs">Lưu hồ sơ</button>
          </div>
        </div>
      </section>
    </div>
  </div>

  <!-- MODAL: EDGE RULE -->
  <div id="edgeRuleModal" class="fixed inset-0 bg-[#171B26]/50 backdrop-blur-[2px] z-50 flex items-center justify-center p-4 hidden">
    <div class="bg-white border border-[#E4E7EC] rounded-2xl max-w-lg w-full p-6 shadow-xl">
      <div class="flex items-start gap-3.5">
        <div class="w-11 h-11 rounded-xl bg-[#FFF4E0] text-[#9A5A06] flex items-center justify-center text-xl flex-shrink-0">
          <i class="fa-solid fa-triangle-exclamation"></i>
        </div>
        <div>
          <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#FFF4E0] text-[#9A5A06] uppercase">RULE_MANDATORY_EDGE_CASE_TEST</span>
          <h2 class="text-base font-bold text-[#171B26] mt-1">Yêu cầu Bổ sung Test Biên</h2>
          <p id="edgeModalMsg" class="text-xs text-[#353B48] mt-1.5 leading-relaxed"></p>
        </div>
      </div>
      <div class="bg-[#F5F6F8] rounded-xl p-3 border border-[#E4E7EC] mt-4 text-xs">
        <p class="font-semibold text-[#9A5A06] mb-1">Yêu cầu hành động:</p>
        <p class="text-[#353B48]">Vui lòng thêm ít nhất <strong id="modalMissingCount" class="text-[#D0372D]">2</strong> test case biên hợp lệ vào khung <em>"Bộ Test Biên Tự Tạo"</em>.</p>
      </div>
      <div class="mt-5 flex justify-end">
        <button onclick="closeEdgeModal()" class="btn-primary px-4 py-2 text-xs">Đi Đến Tạo Test Biên</button>
      </div>
    </div>
  </div>

  <!-- MODAL: CODE TRACING -->
  <div id="codeTracingModal" class="fixed inset-0 bg-[#171B26]/50 backdrop-blur-[2px] z-50 flex items-center justify-center p-4 hidden">
    <div class="bg-white border border-[#E4E7EC] rounded-2xl max-w-2xl w-full p-6 shadow-xl max-h-[90vh] flex flex-col">
      <div class="flex items-start justify-between border-b border-[#EFF1F4] pb-3 mb-3">
        <div>
          <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#FDEDEC] text-[#D0372D] uppercase">RULE_AI_DEPENDENCY_WARNING</span>
          <h2 id="tracingModalTitle" class="text-base font-bold text-[#171B26] mt-1">Thử thách Code Tracing (Mental Execution)</h2>
        </div>
        <button onclick="closeTracingModal()" class="text-[#5D6575] hover:text-[#171B26]"><i class="fa-solid fa-xmark text-lg"></i></button>
      </div>
      <div class="text-xs space-y-1.5 mb-3 bg-[#F5F6F8] p-3 rounded-xl border border-[#E4E7EC]">
        <p id="tracingProblemContext" class="font-semibold text-[#1F2537]"></p>
        <p id="tracingDescription" class="text-[#5D6575]"></p>
      </div>
      <div id="tracingQuestionsContainer" class="flex-1 overflow-y-auto space-y-3 pr-1 text-xs"></div>
      <div id="tracingFeedbackArea" class="mt-3 p-3 rounded-xl text-xs hidden"></div>
      <div class="mt-4 pt-3 border-t border-[#EFF1F4] flex items-center justify-between">
        <span class="text-[11px] text-[#5D6575]">Đạt tối thiểu 75% để mở khóa nộp bài.</span>
        <div class="flex items-center gap-2">
          <button onclick="closeTracingModal()" class="btn-soft px-3.5 py-1.5 text-xs">Đóng</button>
          <button onclick="submitTracingAnswers()" class="btn-primary px-4 py-1.5 text-xs">Xác nhận Lời giải Tracing</button>
        </div>
      </div>
    </div>
  </div>

  <!-- MODAL: AI ASSISTANT SOCRATIC -->
  <div id="aiAssistantModal" class="fixed inset-0 bg-[#171B26]/50 backdrop-blur-[2px] z-50 flex items-center justify-center p-4 hidden">
    <div class="bg-white border border-[#E4E7EC] rounded-2xl max-w-lg w-full p-5 shadow-xl flex flex-col">
      <div class="flex items-center justify-between border-b border-[#EFF1F4] pb-2.5 mb-3">
        <h3 class="text-sm font-bold text-[#171B26] flex items-center gap-2"><i class="fa-solid fa-robot text-[#B4703E]"></i> Trợ giảng AI Socratic</h3>
        <button onclick="closeAiAssistantModal()" class="text-[#5D6575] hover:text-[#171B26]"><i class="fa-solid fa-xmark"></i></button>
      </div>
      <div class="space-y-2 text-xs">
        <label class="text-[#5D6575] font-semibold">Nhập câu hỏi gửi AI:</label>
        <textarea id="aiPromptInput" rows="3" placeholder="Ví dụ: 'Gợi ý phân rã thuật toán'..." class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg p-2.5 text-[#171B26] focus:outline-none focus:border-[#1F2537] text-xs"></textarea>
        <div class="flex flex-wrap gap-1.5">
          <button onclick="setAiPromptPreset('Gợi ý tư duy Socratic')" class="btn-soft px-2.5 py-1 text-[11px]">Gợi ý Socratic</button>
          <button onclick="setAiPromptPreset('Cho xin code giải sẵn hoàn chỉnh')" class="btn-soft px-2.5 py-1 text-[11px] text-[#9A5A06]">Test xin code AI (Rule 1)</button>
        </div>
        <div class="flex justify-end pt-1">
          <button onclick="sendAiPrompt()" class="btn-primary px-4 py-1.5 text-xs flex items-center gap-1.5"><i class="fa-solid fa-paper-plane"></i> Gửi Yêu Cầu</button>
        </div>
      </div>
      <div id="aiResponseCard" class="mt-3 p-3 bg-[#F5F6F8] rounded-xl border border-[#E4E7EC] text-xs hidden">
        <div class="flex items-center justify-between mb-1.5">
          <span class="font-bold text-[#1F2537]">Phản hồi AI Socratic:</span>
          <span id="aiTierBadge" class="text-[10px] text-[#5D6575]"></span>
        </div>
        <div id="aiResponseText" class="text-[#353B48] whitespace-pre-wrap font-mono leading-relaxed"></div>
      </div>
    </div>
  </div>

  <!-- TOAST: AFFECTIVE SUPPORT -->
  <div id="affectAlertToast" class="fixed bottom-4 right-4 max-w-md w-full bg-white border border-[#EBD5C3] rounded-2xl p-4 shadow-xl z-40 hidden">
    <div class="flex items-start gap-3">
      <div class="w-9 h-9 rounded-xl bg-[#FFF4E0] text-[#9A5A06] flex items-center justify-center text-sm flex-shrink-0"><i class="fa-solid fa-heart-pulse"></i></div>
      <div class="flex-1">
        <div class="flex items-center justify-between">
          <span class="text-[10px] font-bold text-[#9A5A06] uppercase tracking-wider">Hỗ trợ Sư phạm</span>
          <button onclick="dismissAffectToast()" class="text-[#5D6575] hover:text-[#171B26] text-xs"><i class="fa-solid fa-xmark"></i></button>
        </div>
        <p id="affectToastMsg" class="text-xs text-[#353B48] mt-1 leading-relaxed"></p>
        <div class="mt-2.5 flex items-center gap-2">
          <button onclick="openAiAssistantModal(); dismissAffectToast();" class="btn-primary px-2.5 py-1 text-[11px]">Xem Gợi ý Socratic</button>
          <button onclick="dismissAffectToast()" class="btn-soft px-2.5 py-1 text-[11px]">Tự suy nghĩ tiếp</button>
        </div>
      </div>
    </div>
  </div>

  <!-- MODAL: RUBRIC RESULT & CHECK-IN -->
  <div id="rubricResultModal" class="fixed inset-0 bg-[#171B26]/50 backdrop-blur-[2px] z-50 flex items-center justify-center p-4 hidden">
    <div class="bg-white border border-[#E4E7EC] rounded-2xl max-w-xl w-full p-6 shadow-xl max-h-[92vh] overflow-y-auto">
      <div class="flex items-center justify-between border-b border-[#EFF1F4] pb-3 mb-4">
        <div>
          <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#E6F4EC] text-[#1E7B52] uppercase">Kết quả Đánh giá Năng lực</span>
          <h2 class="text-base font-bold text-[#171B26] mt-1">Báo cáo Theo Khung PROG-COMP-AI-SPTH-2026</h2>
        </div>
        <div id="modalTierBadge" class="px-3 py-1 rounded-full text-xs font-bold bg-[#F1F3F7] text-[#1F2537]">PROFICIENT</div>
      </div>

      <div class="grid grid-cols-2 gap-3 text-xs mb-4">
        <div class="bg-[#F5F6F8] p-3 rounded-xl border border-[#E4E7EC]">
          <span class="text-[#5D6575]">Test chuẩn vượt qua:</span>
          <p id="modalStdPassed" class="text-base font-bold text-[#1E7B52] mt-0.5">4/4 (100%)</p>
        </div>
        <div class="bg-[#F5F6F8] p-3 rounded-xl border border-[#E4E7EC]">
          <span class="text-[#5D6575]">Test biên tự tạo:</span>
          <p id="modalEdgePassed" class="text-base font-bold text-[#9A5A06] mt-0.5">2/2</p>
        </div>
      </div>

      <div class="bg-[#F5F6F8] rounded-xl p-3.5 border border-[#E4E7EC] text-xs mb-4">
        <h4 class="font-bold text-[#171B26] mb-2">Điểm Chi tiết 6 Miền Năng lực (Thang 1.0 – 4.0):</h4>
        <div id="domainScoresList" class="space-y-1.5"></div>
      </div>

      <div id="checkinCard" class="bg-[#FBF4EE] rounded-xl p-3.5 border border-[#EBD5C3] text-xs mb-4 space-y-2.5">
        <div class="flex items-center justify-between">
          <span class="font-bold text-[#93562C]"><i class="fa-solid fa-face-smile mr-1"></i> Cảm nhận nhanh của bạn sau lượt nộp này</span>
          <span id="checkinStatus" class="text-[11px] font-semibold text-[#1E7B52]"></span>
        </div>
        <div class="flex flex-wrap gap-1.5" id="checkinMoodBtns">
          <button type="button" onclick="setCheckinMood(4)" data-mood="4" class="chk-mood px-2.5 py-1 rounded-lg bg-white border border-[#E4E7EC] text-xs">😄 Hứng thú</button>
          <button type="button" onclick="setCheckinMood(3)" data-mood="3" class="chk-mood px-2.5 py-1 rounded-lg bg-white border border-[#E4E7EC] text-xs">🙂 Bình thường</button>
          <button type="button" onclick="setCheckinMood(2)" data-mood="2" class="chk-mood px-2.5 py-1 rounded-lg bg-white border border-[#E4E7EC] text-xs">😕 Bối rối</button>
          <button type="button" onclick="setCheckinMood(1)" data-mood="1" class="chk-mood px-2.5 py-1 rounded-lg bg-white border border-[#E4E7EC] text-xs">😩 Mệt / Nản</button>
        </div>
        <div class="flex flex-wrap items-center gap-1.5" id="checkinDiffBtns">
          <span class="text-[#5D6575] mr-1">Độ khó:</span>
          <button type="button" onclick="setCheckinDiff(1)" data-diff="1" class="chk-diff px-2.5 py-0.5 rounded bg-white border border-[#E4E7EC] text-xs">Dễ</button>
          <button type="button" onclick="setCheckinDiff(2)" data-diff="2" class="chk-diff px-2.5 py-0.5 rounded bg-white border border-[#E4E7EC] text-xs">Vừa sức</button>
          <button type="button" onclick="setCheckinDiff(3)" data-diff="3" class="chk-diff px-2.5 py-0.5 rounded bg-white border border-[#E4E7EC] text-xs">Khó</button>
        </div>
        <div class="flex gap-2">
          <input id="checkinNote" type="text" maxlength="300" placeholder="Ghi chú ngắn chỗ bạn thấy khó (tùy chọn)..." class="flex-1 bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 text-xs">
          <button type="button" onclick="submitCheckin()" class="btn-primary px-3.5 py-1.5 text-xs">Gửi</button>
        </div>
      </div>

      <div class="flex justify-end">
      <div class="flex items-center justify-end gap-2 mt-4">
        <a id="rubricPdfLink" href="#" target="_blank" class="hidden btn-soft px-4 py-2 text-xs text-[#D0372D] font-semibold"><i class="fa-solid fa-file-pdf mr-1"></i>Tải Báo cáo PDF</a>
        <button onclick="closeRubricModal()" class="btn-soft px-4 py-2 text-xs">Đóng</button>
      </div>
      </div>
    </div>
  </div>

  <script>
/*__COMMON_JS__*/
    let editor, currentTask = null, customEdgeTests = [], me = null, adaptationEnabled = true;
    let taskOpenedAt = Date.now(), currentChallenge = null, pendingEdit = null;
    let lastSubmissionId = null, selectedMood = null, selectedDiff = null, currentSurveyAnswers = {};

    function toggleStudentSidebar() {
      const sb = document.getElementById('studentSidebar');
      const collapsed = sb.classList.toggle('sidebar-collapsed');
      try { localStorage.setItem('pe_stu_sb_collapsed', collapsed ? '1' : '0'); } catch(e) {}
      if (editor) setTimeout(() => editor.refresh(), 50);
    }
    (function(){ try { if (localStorage.getItem('pe_stu_sb_collapsed') === '1') document.getElementById('studentSidebar').classList.add('sidebar-collapsed'); } catch(e) {} })();

    function switchStudentMenu(view) {
      const map = {home: 'studentHomeView', ide: 'ideWorkspaceView', skills: 'studentSkillsView', survey: 'studentSurveyView', profile: 'studentProfileView'};
      Object.entries(map).forEach(([k, id]) => document.getElementById(id).classList.toggle('hidden', k !== view));
      document.querySelectorAll('[data-menu]').forEach(b => b.classList.toggle('active', b.dataset.menu === view));
      if (view === 'ide' && editor) setTimeout(() => editor.refresh(), 50);
      if (view === 'skills') loadSkillsAndBehavior();
      if (view === 'survey') loadStudentSurvey(document.getElementById('surveyWaveSelect').value);
      if (view === 'profile') loadStudentProfile();
    }
    function switchHomeView(view) { switchStudentMenu(view); }

    async function loadHomeDashboard(tasks) {
      document.getElementById('homeWelcomeName').textContent = (me && (me.full_name || me.username)) || 'bạn';
      const grid = document.getElementById('homeTasksGrid'); grid.innerHTML = '';
      (tasks || []).forEach(t => {
        const div = document.createElement('div');
        div.className = 'p-4 rounded-xl bg-[#F5F6F8] border border-[#E4E7EC] flex flex-col justify-between gap-3';
        div.innerHTML = `<div>
          <div class="flex items-center justify-between mb-1.5">
            <span class="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-white border border-[#E4E7EC] text-[#1F2537]">${esc(t.category || 'Algorithm')}</span>
            <span class="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#FFF4E0] text-[#9A5A06]">${esc(t.difficulty || 'Medium')}</span>
          </div>
          <div class="font-bold text-sm text-[#171B26]">${esc(t.title)}</div>
        </div>
        <button class="btn-primary px-3 py-2 text-xs w-full open-task-btn"><i class="fa-solid fa-play mr-1.5"></i>Mở trong Web IDE</button>`;
        div.querySelector('.open-task-btn').onclick = () => {
          document.getElementById('taskSelect').value = t.id;
          loadTask(t.id);
          switchStudentMenu('ide');
        };
        grid.appendChild(div);
      });
      try {
        const [bhRes, skRes, subRes, asgRes] = await Promise.all([
          api('/api/student/my-behavior'), api('/api/student/skills'), api('/api/submissions/' + encodeURIComponent(me.id)), api('/api/student/assignments')
        ]);
        const bh = await bhRes.json(), sk = await skRes.json(), subs = await subRes.json(), asgData = asgRes.ok ? await asgRes.json() : {assignments: []};
        const asgBox = document.getElementById('homeAssignmentsBox');
        const asgs = asgData.assignments || [];
        if (asgBox) {
          asgBox.innerHTML = asgs.length ? asgs.slice(0, 5).map(a => {
            const done = a.status === 'completed';
            const badge = done ? 'bg-[#E6F4EC] text-[#1E7B52]' : 'bg-[#FDF4E7] text-[#9A5A06]';
            const btn = (!done && a.task_id) ? `<button onclick="document.getElementById('taskSelect').value='${esc(a.task_id)}'; loadTask('${esc(a.task_id)}'); switchStudentMenu('ide');" class="btn-primary px-2.5 py-1 text-[11px] mt-1.5">Thực hiện ngay</button>` : '';
            return `<div class="p-2.5 rounded-xl bg-[#F5F6F8] border border-[#E4E7EC]">
              <div class="flex items-center justify-between gap-2 mb-1">
                <span class="font-bold text-[#171B26]">${esc(a.action_label)}</span>
                <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${badge}">${done ? 'Đã hoàn thành' : 'Chờ làm'}</span>
              </div>
              <div class="text-[#353B48]">${esc(a.reason)}</div>
              ${btn}
            </div>`;
          }).join('') : 'Chưa có nhiệm vụ thích ứng nào.';
        }
        document.getElementById('homeStatSubs').textContent = Array.isArray(subs) ? subs.length : 0;
        document.getElementById('homeStatBh').textContent = bh.average_score !== null && bh.average_score !== undefined ? (bh.average_score + '/100') : '—';
        document.getElementById('homeStatSkills').textContent = (sk.skills || []).length;
        document.getElementById('homeStatDue').textContent = sk.due_reviews_count || 0;
        const rec = document.getElementById('homeRecommendedBox');
        if (sk.recommended_task) {
          rec.innerHTML = `<div class="p-3 rounded-xl bg-[#FBF4EE] border border-[#EBD5C3]">
            <div class="font-bold text-[#93562C] mb-1">${esc(sk.recommended_task.title)}</div>
            <div class="text-[11px] text-[#5D6575] mb-2">${esc(sk.recommended_task.category || '')} • ${esc(sk.recommended_task.difficulty || '')}</div>
            <button onclick="document.getElementById('taskSelect').value='${esc(sk.recommended_task.id)}'; loadTask('${esc(sk.recommended_task.id)}'); switchStudentMenu('ide');" class="btn-primary px-3 py-1.5 text-xs">Làm bài này</button>
          </div>`;
        } else {
          rec.textContent = 'Hoàn thành bài đầu tiên để hệ thống gợi ý lộ trình phù hợp.';
        }
        const recSubs = document.getElementById('homeRecentSubs');
        if (Array.isArray(subs) && subs.length) {
          recSubs.innerHTML = subs.slice(0, 5).map(s => `<div class="p-2.5 rounded-lg bg-[#F5F6F8] border border-[#E4E7EC] flex items-center justify-between gap-2">
            <span class="font-medium text-[#171B26] truncate max-w-[160px]">${esc(s.task_title)}</span>
            <div class="flex items-center gap-2 shrink-0">
              <span class="font-mono font-bold text-[11px] ${s.test_cases_passed_ratio >= 1 ? 'text-[#1E7B52]' : 'text-[#9A5A06]'}">${Math.round((s.test_cases_passed_ratio||0)*100)}%</span>
              <a href="/api/student/export-pdf/${esc(s.id || s.submission_id)}" target="_blank" title="Tải báo cáo PDF" class="text-[#D0372D] hover:underline text-[11px] font-semibold"><i class="fa-solid fa-file-pdf"></i></a>
            </div>
          </div>`).join('');
        }
      } catch(e) {}
    }

    function switchIdeTab(name) {
      if (name === 'skills' || name === 'survey' || name === 'profile') switchStudentMenu(name);
    }

    async function loadSkillsAndBehavior() {
      try {
        const [bhRes, skRes] = await Promise.all([api('/api/student/my-behavior'), api('/api/student/skills')]);
        const bh = await bhRes.json(), sk = await skRes.json();
        document.getElementById('bhAvgBadge').textContent = (bh.average_score ?? '—') + '/100 (' + ((bh.overall_level || {}).label || '') + ')';
        const bhBox = document.getElementById('studentBehaviorList'); bhBox.innerHTML = '';
        Object.values(bh.metrics || {}).forEach(m => {
          const sc = m.score === null ? 0 : m.score;
          const bar = m.score === null ? 'bg-[#CBD5E1]' : (sc >= 75 ? 'bg-[#1E7B52]' : (sc >= 55 ? 'bg-[#1F2537]' : 'bg-[#B4703E]'));
          const div = document.createElement('div');
          div.innerHTML = `<div class="flex justify-between font-semibold mb-1"><span>${esc(m.name)}</span><span class="font-mono text-[#5D6575]">${esc(m.value)}</span></div>
            <div class="w-full h-2 bg-[#EFF1F4] rounded-full overflow-hidden"><div class="h-full ${bar}" style="width:${sc}%"></div></div>
            <p class="text-[11px] text-[#5D6575] mt-0.5">${esc(m.advice)}</p>`;
          bhBox.appendChild(div);
        });
        const skBox = document.getElementById('studentSkillsList'); skBox.innerHTML = '';
        if (!(sk.skills || []).length) {
          skBox.innerHTML = '<p class="text-[#5D6575] italic">Chưa có dữ liệu kỹ năng. Hãy nộp bài đầu tiên để hệ thống ghi nhận.</p>';
        } else {
          sk.skills.forEach(s => {
            const p = Math.round((s.mastery_prob || 0) * 100);
            const div = document.createElement('div');
            div.className = 'p-2.5 rounded-xl bg-[#F5F6F8] border border-[#E4E7EC] flex items-center justify-between';
            div.innerHTML = `<div><div class="font-semibold text-[#171B26]">${esc(s.skill_name)}</div><div class="text-[11px] text-[#5D6575]">Hộp Leitner ${esc(s.leitner_box)} • ${esc(s.mastered_count)}/${esc(s.attempts_count)} đạt</div></div>
              <span class="font-mono font-bold text-xs px-2 py-0.5 rounded-full ${p >= 70 ? 'bg-[#E6F4EC] text-[#1E7B52]' : 'bg-[#FFF4E0] text-[#9A5A06]'}">${p}%</span>`;
            skBox.appendChild(div);
          });
        }
        const recBox = document.getElementById('studentNextRec');
        if (sk.recommended_task) {
          recBox.classList.remove('hidden');
          recBox.innerHTML = `<b>Gợi ý bài tiếp theo:</b> ${esc(sk.recommended_task.title)} <button onclick="loadTask('${esc(sk.recommended_task.id)}'); switchIdeTab('problem');" class="ml-2 underline font-bold text-[#93562C]">Mở bài</button>`;
        } else { recBox.classList.add('hidden'); }
      } catch(e) {}
    }

    async function loadStudentSurvey(wave) {
      const d = await (await api('/api/student/survey/' + encodeURIComponent(wave))).json();
      document.getElementById('surveyWaveDesc').textContent = (d.meta || {}).desc || '';
      currentSurveyAnswers = Object.assign({}, d.answers || {});
      document.getElementById('surveyStatusMsg').textContent = d.submitted ? '✓ Đã nộp đợt ' + d.wave : '';
      const box = document.getElementById('surveyItemsBox'); box.innerHTML = '';
      (d.items || []).forEach(it => {
        const cur = currentSurveyAnswers[it.code];
        const wrap = document.createElement('div');
        wrap.className = 'p-3 rounded-xl bg-[#F5F6F8] border border-[#E4E7EC] space-y-2';
        let btns = [1,2,3,4,5].map(v => `<button type="button" data-code="${esc(it.code)}" data-val="${v}" class="sv-opt px-2.5 py-1 rounded border text-[11px] ${cur===v?'bg-[#1F2537] text-white border-[#1F2537] font-bold':'bg-white border-[#E4E7EC] text-[#353B48]'}">${v}</button>`).join('');
        wrap.innerHTML = `<div class="font-medium text-[#171B26]">${esc(it.text)}</div><div class="flex items-center gap-1.5"><span class="text-[10px] text-[#5D6575]">Hoàn toàn không đồng ý</span>${btns}<span class="text-[10px] text-[#5D6575]">Hoàn toàn đồng ý</span></div>`;
        wrap.querySelectorAll('.sv-opt').forEach(b => b.onclick = () => {
          currentSurveyAnswers[it.code] = parseInt(b.dataset.val, 10);
          wrap.querySelectorAll('.sv-opt').forEach(x => {
            const act = parseInt(x.dataset.val, 10) === currentSurveyAnswers[it.code];
            x.className = 'sv-opt px-2.5 py-1 rounded border text-[11px] ' + (act ? 'bg-[#1F2537] text-white border-[#1F2537] font-bold' : 'bg-white border-[#E4E7EC] text-[#353B48]');
          });
        });
        box.appendChild(wrap);
      });
    }
    async function submitStudentSurvey() {
      const wave = document.getElementById('surveyWaveSelect').value;
      const r = await api('/api/student/survey/' + encodeURIComponent(wave), {method:'POST', body:{answers: currentSurveyAnswers, submit: true}});
      document.getElementById('surveyStatusMsg').textContent = r.ok ? '✓ Đã lưu & nộp phiếu ' + wave : 'Lỗi khi nộp phiếu';
    }

    async function loadStudentProfile() {
      const d = await (await api('/api/student/profile')).json();
      if (d.goal) document.getElementById('profGoal').value = d.goal;
      if (d.pace) document.getElementById('profPace').value = d.pace;
      if (d.when_stuck) document.getElementById('profStuck').value = d.when_stuck;
      if (d.daily_min) document.getElementById('profMinutes').value = d.daily_min;
      if (d.motivation) document.getElementById('profMotivation').value = d.motivation;
      document.getElementById('profNote').value = d.note || '';
    }
    async function saveStudentProfile() {
      const r = await api('/api/student/profile', {method:'POST', body:{
        goal: document.getElementById('profGoal').value, pace: document.getElementById('profPace').value,
        when_stuck: document.getElementById('profStuck').value, daily_min: parseInt(document.getElementById('profMinutes').value,10) || 45,
        motivation: parseInt(document.getElementById('profMotivation').value,10) || 4, note: document.getElementById('profNote').value.trim(),
      }});
      document.getElementById('profSaveMsg').textContent = r.ok ? '✓ Đã lưu hồ sơ.' : 'Không lưu được.';
    }

    function flushPendingEdit() { if (pendingEdit && currentTask) EventBuffer.push('edit', currentTask.id, pendingEdit); pendingEdit = null; }
    setInterval(flushPendingEdit, 2000);
    async function flushTelemetry() { flushPendingEdit(); await EventBuffer.flush(); }

    window.onload = async function() {
      editor = CodeMirror.fromTextArea(document.getElementById('codeEditor'), {
        mode: 'python', theme: 'eclipse', lineNumbers: true, indentUnit: 4, matchBrackets: true, autoCloseBrackets: true
      });
      editor.on('change', function(cm, change) {
        if (!currentTask) return;
        const origin = change.origin || 'unknown';
        const inserted = change.text.join('\\n').length;
        const removed = (change.removed || []).join('\\n').length;
        if (pendingEdit && pendingEdit.origin !== origin) flushPendingEdit();
        if (!pendingEdit) pendingEdit = {origin: origin, inserted_chars: 0, removed_chars: 0, changes: 0};
        pendingEdit.inserted_chars += inserted; pendingEdit.removed_chars += removed; pendingEdit.changes += 1;
        if (origin === 'paste' || origin === 'drop' || origin === 'setValue') flushPendingEdit();
      });
      editor.getWrapperElement().addEventListener('paste', function(e) {
        const txt = (e.clipboardData && e.clipboardData.getData('text')) || '';
        if (currentTask) EventBuffer.push('paste', currentTask.id, {chars: txt.length});
      });
      window.addEventListener('focus', () => { if (currentTask) EventBuffer.push('focus', currentTask.id, {}); });
      window.addEventListener('blur', () => { if (currentTask) EventBuffer.push('blur', currentTask.id, {}); });

      const r = await api('/api/auth/me'); me = await r.json();
      document.getElementById('studentName').textContent = me.full_name || me.username;
      document.getElementById('studentId').textContent = me.username;
      if (me.is_staff) document.getElementById('teacherLink').classList.remove('hidden');
      if (!me.is_staff) ensureConsent();
      if (location.pathname === '/ide') switchHomeView('ide');
      setInterval(updateDebugTimer, 1000);
      setInterval(syncTelemetryWithServer, 15000);
      fetchTasks();
    };

    function updateDebugTimer() {
      const elapsedSec = Math.floor((Date.now() - taskOpenedAt) / 1000);
      document.getElementById('hudDebugTimer').textContent = `${String(Math.floor(elapsedSec/60)).padStart(2,'0')}:${String(elapsedSec%60).padStart(2,'0')}`;
    }
    function showRatio(ratio) {
      const txt = (ratio === null || ratio === undefined) ? '—' : Math.round(ratio * 100) + '%';
      document.getElementById('selfEditRatio').textContent = txt;
      const hud = document.getElementById('hudSelfEdit'); hud.textContent = txt;
      hud.className = (ratio !== null && ratio !== undefined && ratio < 0.15) ? 'text-[#D0372D] font-mono font-bold' : 'text-[#1E7B52] font-mono';
    }
    function applyAdaptation(enabled) {
      adaptationEnabled = !!enabled;
      document.getElementById('aiAssistantBtn').classList.toggle('hidden', !adaptationEnabled);
      document.getElementById('telemetryHud').classList.toggle('xl:flex', adaptationEnabled);
    }
    async function syncTelemetryWithServer() {
      if (!currentTask) return;
      await flushTelemetry();
      try {
        const res = await api('/api/telemetry/analyze', {method: 'POST', body: {task_id: currentTask.id, current_code: editor ? editor.getValue() : ''}});
        if (!res.ok) return;
        const data = await res.json();
        applyAdaptation(data.adaptation_enabled);
        showRatio(data.student_self_edit_ratio);
        const aiSimPercent = Math.round((data.ai_prompt_copy_paste_similarity || 0) * 100);
        const hudAiSim = document.getElementById('hudAiSim');
        hudAiSim.textContent = aiSimPercent + '%';
        hudAiSim.className = aiSimPercent > 85 ? 'text-[#D0372D] font-mono font-bold' : 'text-[#171B26] font-mono';
        updateAffectiveBadge(data.affective_state);
        if (data.affect_details && data.affect_details.should_intervene) showAffectToast(data.pedagogical_empathy_scaffold);
      } catch (e) {}
    }
    function updateAffectiveBadge(state) {
      const badge = document.getElementById('hudAffectBadge'), text = document.getElementById('hudAffectText');
      if (state === 'FRUSTRATED_STUCK') {
        badge.className = 'flex items-center gap-1.5 px-2.5 py-0.5 rounded-md bg-[#FDEDEC] text-[#D0372D] font-semibold';
        text.textContent = 'Nản chí (Frustrated)';
      } else if (state === 'CONFUSED_STRUGGLING') {
        badge.className = 'flex items-center gap-1.5 px-2.5 py-0.5 rounded-md bg-[#FFF4E0] text-[#9A5A06] font-semibold';
        text.textContent = 'Bối rối (Confused)';
      } else {
        badge.className = 'flex items-center gap-1.5 px-2.5 py-0.5 rounded-md bg-[#E6F4EC] text-[#1E7B52] font-semibold';
        text.textContent = 'Tập trung (Flow)';
      }
    }
    function showAffectToast(msg) { if (!adaptationEnabled) return; document.getElementById('affectToastMsg').textContent = msg; document.getElementById('affectAlertToast').classList.remove('hidden'); }
    function dismissAffectToast() { document.getElementById('affectAlertToast').classList.add('hidden'); }

    function formatInlineRich(raw) {
      let s = esc(raw || '');
      s = s.replace(/\*\*([^*]+)\*\*/g, '<strong class="font-semibold text-[#171B26]">$1</strong>');
      s = s.replace(/`([^`]+)`/g, '<code class="px-1.5 py-0.5 rounded bg-[#F1F3F7] text-[#1F2537] font-mono text-[12px] font-medium">$1</code>');
      s = s.replace(/\\bO\\(([^)]+)\\)/g, '\\\\(O($1)\\\\)');
      return s;
    }
    function formatRichText(raw) {
      const lines = String(raw || '').split('\\n');
      let html = '', inList = false;
      for (const line of lines) {
        const t = line.trim();
        if (t.startsWith('- ')) {
          if (!inList) { html += '<ul class="list-disc list-inside space-y-1 pl-1 text-[#353B48]">'; inList = true; }
          html += '<li>' + formatInlineRich(t.slice(2)) + '</li>';
        } else {
          if (inList) { html += '</ul>'; inList = false; }
          if (t) html += '<p>' + formatInlineRich(t) + '</p>';
        }
      }
      if (inList) html += '</ul>';
      return html;
    }
    function formatConstraints(raw) {
      return esc(raw || '').split(';').map(part => {
        let p = part.trim();
        if (!p) return '';
        if (/[<>^]|<=|>=/.test(p) && !/[àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]/i.test(p)) {
          p = '\\\\(' + p.replace(/&lt;=/g, '\\\\le ').replace(/&gt;=/g, '\\\\ge ').replace(/&lt;/g, '<').replace(/&gt;/g, '>') + '\\\\)';
        }
        return '<span class="inline-block mr-3">' + p + '</span>';
      }).join('');
    }
    function renderMathSafe(el) {
      if (el && typeof renderMathInElement === 'function') {
        renderMathInElement(el, {
          delimiters: [{left: '$$', right: '$$', display: true}, {left: '\\\\(', right: '\\\\)', display: false}, {left: '$', right: '$', display: false}],
          throwOnError: false
        });
      }
    }

    async function fetchTasks() {
      try {
        const tasks = await (await api('/api/tasks')).json();
        const select = document.getElementById('taskSelect'); select.innerHTML = '';
        tasks.forEach(t => { const opt = document.createElement('option'); opt.value = t.id; opt.textContent = t.title; select.appendChild(opt); });
        loadHomeDashboard(tasks);
        if (tasks.length > 0) loadTask(tasks[0].id);
      } catch (e) { console.error(e); }
    }
    async function loadTask(taskId) {
      try {
        await flushTelemetry();
        const res = await api('/api/tasks/' + encodeURIComponent(taskId));
        currentTask = null;
        const task = await res.json();
        document.getElementById('taskTitle').textContent = task.title;
        document.getElementById('taskCategory').textContent = task.category;
        document.getElementById('taskDifficulty').textContent = task.difficulty;
        document.getElementById('taskDesc').innerHTML = formatRichText(task.description);
        document.getElementById('taskInputFmt').innerHTML = formatInlineRich(task.input_format);
        document.getElementById('taskOutputFmt').innerHTML = formatInlineRich(task.output_format);
        document.getElementById('taskConstraints').innerHTML = formatConstraints(task.constraints);
        const hintsUl = document.getElementById('edgeHintsList'); hintsUl.innerHTML = '';
        (task.edge_case_hints || []).forEach(h => { const li = document.createElement('li'); li.innerHTML = formatInlineRich(h).replaceAll('-&gt;', '→'); hintsUl.appendChild(li); });
        renderMathSafe(document.getElementById('ideWorkspaceView'));
        editor.setValue((task.boilerplates && task.boilerplates[currentLang]) || task.boilerplate_code);
        currentTask = task;
        updateEdgeInputHint(task);
        EventBuffer.push('task_open', task.id, {public_tests: task.public_tests_count, hidden_tests: task.hidden_tests_count});
        await flushTelemetry();
        customEdgeTests = []; renderEdgeTestsTable(); taskOpenedAt = Date.now();
        document.getElementById('tracingStatusBadge').classList.add('hidden');
        showRatio(null); syncTelemetryWithServer();
      } catch (e) { console.error(e); }
    }
    let currentLang = 'python';
    function changeLanguage(lang) {
      currentLang = lang || 'python';
      const modes = {python: 'python', cpp: 'text/x-c++src', java: 'text/x-java'};
      if (editor) editor.setOption('mode', modes[currentLang] || 'python');
      if (currentTask) {
        const bp = (currentTask.boilerplates && currentTask.boilerplates[currentLang]) || currentTask.boilerplate_code;
        editor.setValue(bp);
      }
    }
    function resetBoilerplate() {
      if (currentTask) editor.setValue((currentTask.boilerplates && currentTask.boilerplates[currentLang]) || currentTask.boilerplate_code);
    }

    function updateEdgeInputHint(task) {
      const hint = document.getElementById('edgeInputHint');
      const inp = document.getElementById('edgeInput');
      if (!hint || !inp || !task) return;
      const inf = (task.input_format || '').toLowerCase();
      if (task.io_mode === 'stdio') {
        hint.textContent = 'Chế độ Lập trình Thi đấu (STDIN): nhập nhiều dòng như đề bài (vd: dòng 1 là N, dòng 2 là dãy số).';
        inp.placeholder = '4\\n1 2 3 4';
      } else if (!inf.includes('list') && inf.includes('int')) {
        hint.textContent = 'Nhập 1 số nguyên n (vd: 5) hoặc JSON.';
        inp.placeholder = '5';
      } else if (inf.includes('list') && !inf.includes(',')) {
        hint.textContent = 'Nhập dãy số cách nhau khoảng trắng (vd: -2 1 -3 4, để trống nếu rỗng) hoặc JSON.';
        inp.placeholder = '-2 1 -3 4';
      } else {
        const key2 = inf.includes('k:') ? 'k' : 'target';
        hint.textContent = `Dòng 1: dãy nums (vd: 1 2 3 4 5, để trống nếu rỗng) • Dòng 2: ${key2} (vd: 4) — hoặc JSON`;
        inp.placeholder = '1 2 3 4 5\\n4';
      }
    }

    function parseIntListLine(line) {
      const s = (line || '').trim();
      if (!s || s === '[]' || s.toLowerCase() === 'empty') return [];
      const cleaned = s.replace(/^\\[|\\]$/g, '').trim();
      if (!cleaned) return [];
      const parts = cleaned.split(/[\\s,]+/).filter(Boolean);
      const nums = parts.map(x => Number(x));
      if (nums.some(x => !Number.isInteger(x))) throw new Error('Dãy số phải là các số nguyên cách nhau bởi dấu cách.');
      return nums;
    }

    function parseEdgeInputText(raw, task) {
      const t = raw.trim();
      if (task && task.io_mode === 'stdio') return {stdin: raw.replace(/\\r/g, '')};
      if (t.startsWith('{')) return JSON.parse(t);
      const inf = ((task && task.input_format) || '').toLowerCase();
      const lines = raw.replace(/\\r/g, '').split('\\n');
      if (!inf.includes('list') && inf.includes('int')) {
        const n = Number((lines[0] || '').trim());
        if (!Number.isInteger(n)) throw new Error('Vui lòng nhập 1 số nguyên hợp lệ.');
        return {n};
      }
      if (inf.includes('list') && !inf.includes(',')) {
        return {nums: parseIntListLine(lines[0] || '')};
      }
      const key2 = inf.includes('k:') ? 'k' : 'target';
      if (lines.length < 2 || lines[1].trim() === '') {
        throw new Error(`Cần 2 dòng: Dòng 1 là dãy nums (có thể để trống), Dòng 2 là ${key2}.`);
      }
      const nums = parseIntListLine(lines[0]);
      const v2 = Number(lines[1].trim());
      if (!Number.isInteger(v2)) throw new Error(`Dòng 2 (${key2}) phải là số nguyên.`);
      const obj = {nums};
      obj[key2] = v2;
      return obj;
    }

    function addCustomEdgeTest() {
      const rawIn = document.getElementById('edgeInput').value;
      const inVal = rawIn.trim(), expVal = document.getElementById('edgeExpected').value.trim(), descVal = document.getElementById('edgeDesc').value.trim();
      if ((!inVal && !(currentTask && (currentTask.input_format || '').toLowerCase().includes('list') && rawIn.includes('\\n'))) || !expVal) {
        alert('Vui lòng nhập cả dữ liệu đầu vào và kết quả mong đợi!'); return;
      }
      let parsedIn, parsedExp;
      try {
        parsedIn = parseEdgeInputText(rawIn, currentTask);
      } catch (e) {
        alert('Định dạng đầu vào chưa hợp lệ: ' + (e.message || e)); return;
      }
      if (currentTask && currentTask.io_mode === 'stdio') {
        parsedExp = expVal;
      } else {
        try { parsedExp = JSON.parse(expVal); } catch (e) { parsedExp = expVal; }
      }
      customEdgeTests.push({input_args: parsedIn, expected_output: parsedExp, edge_description: (descVal || 'Trường hợp biên tùy chỉnh').slice(0, 300)});
      if (currentTask) EventBuffer.push('edge_test_added', currentTask.id, {count: customEdgeTests.length});
      document.getElementById('edgeInput').value = ''; document.getElementById('edgeExpected').value = ''; document.getElementById('edgeDesc').value = '';
      renderEdgeTestsTable();
    }
    function removeEdgeTest(index) {
      customEdgeTests.splice(index, 1);
      if (currentTask) EventBuffer.push('edge_test_removed', currentTask.id, {count: customEdgeTests.length});
      renderEdgeTestsTable();
    }
    function renderEdgeTestsTable() {
      const tbody = document.getElementById('edgeTestsTableBody'), badge = document.getElementById('edgeCountBadge');
      const need = (currentTask && currentTask.min_custom_edge_tests) || 2, n = customEdgeTests.length;
      if (n >= need) {
        badge.className = 'px-3 py-1 rounded-full text-xs font-bold bg-[#E6F4EC] text-[#1E7B52] flex items-center gap-1.5';
        badge.innerHTML = '<i class="fa-solid fa-circle-check"></i> Đã tạo: ' + esc(n) + '/' + esc(need) + ' test biên';
      } else {
        badge.className = 'px-3 py-1 rounded-full text-xs font-bold bg-[#FDEDEC] text-[#D0372D] flex items-center gap-1.5';
        badge.innerHTML = '<i class="fa-solid fa-triangle-exclamation"></i> Test Biên Đã Tạo: ' + esc(n) + '/' + esc(need);
      }
      if (n === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="py-3 text-center text-[#98A0AE] italic">Chưa có test case biên nào. Hãy thêm ở trên để đáp ứng chuẩn sư phạm.</td></tr>';
        return;
      }
      tbody.innerHTML = '';
      customEdgeTests.forEach((t, idx) => {
        const tr = document.createElement('tr'); tr.className = 'border-b border-[#EFF1F4] hover:bg-[#F5F6F8]';
        tr.innerHTML = `<td class="py-2 px-2 text-[#5D6575] font-mono">${idx+1}</td>
          <td class="py-2 px-2 text-[#171B26] font-mono text-[11px] max-w-[140px] truncate">${esc(JSON.stringify(t.input_args))}</td>
          <td class="py-2 px-2 text-[#1E7B52] font-mono text-[11px] max-w-[80px] truncate">${esc(JSON.stringify(t.expected_output))}</td>
          <td class="py-2 px-2 text-[11px]"><span class="bg-[#FFF4E0] text-[#9A5A06] px-2 py-0.5 rounded-full font-medium">${esc(t.edge_description)}</span></td>
          <td class="py-2 px-2 text-right"><button class="text-[#D0372D] hover:opacity-75 text-xs"><i class="fa-solid fa-trash"></i></button></td>`;
        tr.querySelector('button').onclick = () => removeEdgeTest(idx);
        tbody.appendChild(tr);
      });
    }

    async function runSandbox() {
      if (!currentTask) return;
      document.getElementById('resultsCard').classList.remove('hidden');
      await flushTelemetry();
      try {
        const res = await api('/api/sandbox/run-tests', {method: 'POST', body: {task_id: currentTask.id, code_snippet: editor.getValue(), language: currentLang, custom_edge_tests: customEdgeTests}});
        const data = await res.json();
        if (!res.ok) { alert(typeof data.detail === 'string' ? data.detail : 'Dữ liệu không hợp lệ'); return; }
        renderResults(data);
      } catch (e) { alert('Lỗi kết nối Sandbox: ' + e); }
    }
    async function runSandboxOnlyEdges() {
      if (customEdgeTests.length === 0) { alert('Bạn chưa tạo test biên nào! Vui lòng thêm test biên trước.'); return; }
      runSandbox();
    }
    async function submitSolution() {
      if (!currentTask) return;
      await flushTelemetry();
      try {
        const explEl = document.getElementById('pedagogicalExplanation');
        const res = await api('/api/sandbox/submit', {method: 'POST', body: {task_id: currentTask.id, code_snippet: editor.getValue(), language: currentLang, custom_edge_tests: customEdgeTests, pedagogical_explanation: explEl ? explEl.value : ''}});
        const data = await res.json();
        if (!res.ok) { alert(typeof data.detail === 'string' ? data.detail : 'Dữ liệu không hợp lệ'); return; }
        renderResults(data.execution); showRatio(data.student_self_edit_ratio);
        if (data.status === 'code_tracing_required' && data.code_tracing_challenge) { openTracingModal(data.code_tracing_challenge); return; }
        if (data.is_edge_rule_triggered) {
          const edgeAlert = (data.pedagogical_rule_alerts || []).find(a => a.rule_id === 'RULE_MANDATORY_EDGE_CASE_TEST');
          document.getElementById('edgeModalMsg').textContent = edgeAlert ? edgeAlert.message : 'Yêu cầu tự thiết kế tối thiểu 2 test biên hợp lệ.';
          document.getElementById('modalMissingCount').textContent = edgeAlert ? edgeAlert.missing_count : 2;
          document.getElementById('edgeRuleModal').classList.remove('hidden'); return;
        }
        openRubricModal(data);
      } catch (e) { alert('Lỗi nộp bài: ' + e); }
    }

    async function triggerTracingModalManual() {
      if (!currentTask) return;
      try {
        const res = await api('/api/code-tracing/challenge?task_id=' + encodeURIComponent(currentTask.id));
        const data = await res.json();
        if (!res.ok) { alert(typeof data.detail === 'string' ? data.detail : 'Chưa có thử thách'); return; }
        openTracingModal(data);
      } catch (e) { alert('Lỗi tải Code Tracing: ' + e); }
    }
    function openTracingModal(challenge) {
      currentChallenge = challenge;
      if (currentTask) EventBuffer.push('tracing_open', currentTask.id, {challenge_id: challenge.challenge_id});
      document.getElementById('tracingModalTitle').textContent = challenge.title || 'Thử thách Code Tracing';
      document.getElementById('tracingProblemContext').textContent = challenge.problem_context || '';
      document.getElementById('tracingDescription').textContent = challenge.description || '';
      const container = document.getElementById('tracingQuestionsContainer'); container.innerHTML = '';
      (challenge.questions || []).forEach((q, idx) => {
        const div = document.createElement('div');
        div.className = 'bg-[#F5F6F8] p-3 rounded-xl border border-[#E4E7EC] space-y-2';
        div.innerHTML = `<p class="font-semibold text-[#171B26]"><span class="text-[#1F2537] font-bold">Câu ${idx+1}:</span> ${esc(q.prompt)}</p>
          <input type="text" placeholder="Nhập câu trả lời của bạn..." class="w-full bg-white border border-[#E4E7EC] rounded-lg px-3 py-1.5 text-[#171B26] font-mono text-xs focus:outline-none focus:border-[#1F2537]">`;
        div.querySelector('input').dataset.qid = q.id;
        container.appendChild(div);
      });
      document.getElementById('tracingFeedbackArea').classList.add('hidden');
      document.getElementById('codeTracingModal').classList.remove('hidden');
    }
    function closeTracingModal() { document.getElementById('codeTracingModal').classList.add('hidden'); }
    async function submitTracingAnswers() {
      if (!currentChallenge || !currentTask) return;
      const answers = {};
      document.querySelectorAll('#tracingQuestionsContainer input').forEach(inp => { answers[inp.dataset.qid] = inp.value.trim(); });
      try {
        const res = await api('/api/code-tracing/verify', {method: 'POST', body: {task_id: currentTask.id, challenge_id: currentChallenge.challenge_id, answers: answers}});
        const result = await res.json();
        const fbArea = document.getElementById('tracingFeedbackArea'); fbArea.classList.remove('hidden');
        if (!res.ok) { fbArea.className = 'mt-3 p-3 rounded-xl text-xs bg-[#FDEDEC] text-[#D0372D]'; fbArea.textContent = typeof result.detail === 'string' ? result.detail : 'Không thẩm định được.'; return; }
        if (result.passed) {
          document.getElementById('tracingStatusBadge').classList.remove('hidden');
          fbArea.className = 'mt-3 p-3 rounded-xl text-xs bg-[#E6F4EC] text-[#1E7B52] space-y-1.5';
          fbArea.innerHTML = `<div class="font-bold"><i class="fa-solid fa-circle-check"></i> ${esc(result.message)}</div><div class="text-[11px]">Điểm: ${esc(result.score_percent)}% (${esc(result.correct_count)}/${esc(result.total_questions)})</div>`;
          setTimeout(() => { closeTracingModal(); alert('✓ Đã hoàn thành Code Tracing. Hãy nhấn "Nộp Bài Đánh Giá Toàn Diện" lại.'); }, 1500);
        } else {
          fbArea.className = 'mt-3 p-3 rounded-xl text-xs bg-[#FDEDEC] text-[#D0372D] space-y-1.5';
          const itemsHtml = (result.feedback_items || []).map(f => `<div class="border-t border-[#F8CECB] pt-1 text-[11px]"><b>${f.status==='CORRECT'?'✓ Đúng':'✗ Chưa đúng'}:</b> ${esc(f.explanation||'')}</div>`).join('');
          fbArea.innerHTML = `<div class="font-bold"><i class="fa-solid fa-circle-xmark"></i> ${esc(result.message)}</div>${itemsHtml}<button class="mt-2 btn-primary px-3 py-1 text-xs" id="newChallengeBtn">Nhận thử thách mới</button>`;
          document.getElementById('newChallengeBtn').onclick = triggerTracingModalManual;
        }
      } catch (e) { alert('Lỗi thẩm định Tracing: ' + e); }
    }

    function openAiAssistantModal() {
      if (!adaptationEnabled) return;
      if (currentTask) EventBuffer.push('assistant_open', currentTask.id, {});
      document.getElementById('aiAssistantModal').classList.remove('hidden');
      document.getElementById('aiPromptInput').focus();
    }
    function closeAiAssistantModal() { document.getElementById('aiAssistantModal').classList.add('hidden'); }
    function setAiPromptPreset(text) { document.getElementById('aiPromptInput').value = text; }
    async function sendAiPrompt() {
      const prompt = document.getElementById('aiPromptInput').value.trim();
      if (!prompt || !currentTask) return;
      try {
        const res = await api('/api/ai-assistant/prompt', {method: 'POST', body: {task_id: currentTask.id, prompt: prompt, current_code: editor ? editor.getValue() : ''}});
        const data = await res.json();
        document.getElementById('aiResponseCard').classList.remove('hidden');
        document.getElementById('aiResponseText').textContent = res.ok ? data.message : (typeof data.detail === 'string' ? data.detail : 'Lỗi');
        document.getElementById('aiTierBadge').textContent = data.scaffolding_tier ? ('Bậc: ' + data.scaffolding_tier) : '';
        if (data.enabled === false) applyAdaptation(false);
      } catch (e) { alert('Lỗi kết nối AI: ' + e); }
    }

    function testLabel(r) { return r.hidden ? ('Test ẩn #' + esc(r.test_index)) : ('Test #' + esc(r.test_index) + ': In: <code class="font-mono">' + esc(JSON.stringify(r.input_args)) + '</code> ➔ Exp: <code class="font-mono">' + esc(JSON.stringify(r.expected_output)) + '</code>'); }
    function renderResults(data) {
      data = data || {};
      document.getElementById('resultsCard').classList.remove('hidden');
      document.getElementById('metricsBadge').textContent = `Thời gian chạy: ${data.execution_time_ms || 0}ms`;
      const stdBox = document.getElementById('stdResultsBox');
      stdBox.innerHTML = '<div class="text-[11px] font-bold text-[#5D6575] mb-1">Bộ Test Chuẩn (công khai + ẩn):</div>';
      if (!data.success && data.message) {
        const div = document.createElement('div');
        div.className = 'p-2.5 rounded-lg text-xs bg-[#FDEDEC] border border-[#F8CECB] text-[#D0372D] whitespace-pre-wrap';
        div.textContent = data.message; stdBox.appendChild(div);
      }
      if (data.complexity_warning) {
        const w = document.createElement('div');
        w.className = 'p-2.5 rounded-lg text-xs bg-[#FDF4E7] border border-[#F2D3A8] text-[#9A5A06] flex items-start gap-2 mb-1';
        w.innerHTML = `<i class="fa-solid fa-gauge-high mt-0.5 shrink-0"></i><span>${esc(data.complexity_warning)}</span>`;
        stdBox.appendChild(w);
      }
      (data.standard_results || []).forEach(r => {
        const div = document.createElement('div');
        div.className = `p-2.5 rounded-lg text-xs flex items-center justify-between border ${r.passed ? 'bg-[#E6F4EC] border-[#B7DFC7] text-[#1E7B52]' : 'bg-[#FDEDEC] border-[#F8CECB] text-[#D0372D]'}`;
        div.innerHTML = `<span>${testLabel(r)}${r.error_message ? ' <span>' + esc(r.error_message) + '</span>' : ''}</span><span class="font-bold font-mono">${r.passed ? '✓ PASSED' : '✗ FAILED'} (${esc(r.execution_time_ms)}ms)</span>`;
        stdBox.appendChild(div);
      });
      const edgeBox = document.getElementById('edgeResultsBox');
      edgeBox.innerHTML = '<div class="text-[11px] font-bold text-[#9A5A06] mb-1 mt-2">Bộ Test Biên Tự Tạo:</div>';
      if ((data.edge_results || []).length === 0) { edgeBox.innerHTML += '<div class="text-xs text-[#5D6575] italic p-2 bg-[#F5F6F8] rounded-lg">Chưa có kết quả test biên nào.</div>'; return; }
      data.edge_results.forEach(r => {
        const notes = [];
        if (r.input_valid === false) notes.push('đầu vào không hợp lệ');
        if (r.expected_verified === false) notes.push('kết quả mong đợi chưa đúng');
        if (r.duplicate) notes.push('trùng test biên khác');
        if (r.same_as_public_test) notes.push('trùng test mẫu');
        const div = document.createElement('div');
        div.className = `p-2.5 rounded-lg text-xs flex items-center justify-between border ${r.passed && r.counted ? 'bg-[#E6F4EC] border-[#B7DFC7] text-[#1E7B52]' : 'bg-[#FDEDEC] border-[#F8CECB] text-[#D0372D]'}`;
        div.innerHTML = `<span>[Edge] #${esc(r.test_index)} (${esc(r.edge_description)}): In: <code class="font-mono">${esc(JSON.stringify(r.input_args))}</code> ➔ Exp: <code class="font-mono">${esc(JSON.stringify(r.expected_output))}</code>${notes.length ? '<br><span class="text-[#9A5A06]">Không tính: ' + esc(notes.join('; ')) + '</span>' : ''}</span><span class="font-bold font-mono">${r.passed ? '✓ PASSED' : '✗ FAILED'} (${esc(r.execution_time_ms)}ms)</span>`;
        edgeBox.appendChild(div);
      });
    }
    function closeEdgeModal() { document.getElementById('edgeRuleModal').classList.add('hidden'); document.getElementById('edgeInput').focus(); }

    function setCheckinMood(m) {
      selectedMood = m;
      document.querySelectorAll('.chk-mood').forEach(b => {
        const active = parseInt(b.dataset.mood, 10) === m;
        b.className = 'chk-mood px-2.5 py-1 rounded-lg border text-xs ' + (active ? 'bg-[#1F2537] border-[#1F2537] text-white font-bold' : 'bg-white border-[#E4E7EC] text-[#171B26]');
      });
    }
    function setCheckinDiff(d) {
      selectedDiff = d;
      document.querySelectorAll('.chk-diff').forEach(b => {
        const active = parseInt(b.dataset.diff, 10) === d;
        b.className = 'chk-diff px-2.5 py-0.5 rounded border text-xs ' + (active ? 'bg-[#B4703E] border-[#B4703E] text-white font-bold' : 'bg-white border-[#E4E7EC] text-[#171B26]');
      });
    }
    async function submitCheckin() {
      if (!currentTask || !selectedMood) { document.getElementById('checkinStatus').textContent = 'Hãy chọn cảm xúc trước khi gửi.'; return; }
      const r = await api('/api/student/checkin', {method: 'POST', body: {task_id: currentTask.id, submission_id: lastSubmissionId, mood: selectedMood, perceived_difficulty: selectedDiff, note: document.getElementById('checkinNote').value.trim()}});
      const d = await r.json();
      document.getElementById('checkinStatus').textContent = r.ok ? ('✓ Đã lưu (' + d.mood_emoji + ' ' + d.mood_label + ')') : (typeof d.detail === 'string' ? d.detail : 'Không lưu được');
    }
    function openRubricModal(data) {
      lastSubmissionId = data.submission_id || null; selectedMood = null; selectedDiff = null;
      document.getElementById('checkinNote').value = ''; document.getElementById('checkinStatus').textContent = '';
      document.querySelectorAll('.chk-mood').forEach(b => b.className = 'chk-mood px-2.5 py-1 rounded-lg bg-white border border-[#E4E7EC] text-xs');
      document.querySelectorAll('.chk-diff').forEach(b => b.className = 'chk-diff px-2.5 py-0.5 rounded bg-white border border-[#E4E7EC] text-xs');
      const modal = document.getElementById('rubricResultModal'), assessment = data.rubric_assessment || {}, scores = assessment.domain_scores || {}, labels = assessment.domain_labels || {}, ex = data.execution || {};
      document.getElementById('modalTierBadge').textContent = assessment.overall_tier || '';
      document.getElementById('modalStdPassed').textContent = `${ex.standard_tests_passed || 0}/${ex.standard_tests_total || 0} (${Math.round((ex.test_cases_passed_ratio || 0) * 100)}%)`;
      document.getElementById('modalEdgePassed').textContent = `${ex.edge_tests_passed || 0}/${ex.edge_tests_total || 0} hợp lệ`;
      const list = document.getElementById('domainScoresList'); list.innerHTML = '';
      for (const k of Object.keys(scores)) {
        const val = scores[k], row = document.createElement('div');
        row.className = 'flex items-center justify-between text-xs py-1 border-b border-[#E4E7EC]';
        row.innerHTML = `<span class="text-[#353B48]">${esc(k)}: ${esc(labels[k] || '')}</span><span class="font-mono font-bold ${val >= 3.0 ? 'text-[#1E7B52]' : (val >= 2.0 ? 'text-[#9A5A06]' : 'text-[#D0372D]')}">${esc(val)} / 4.0</span>`;
        list.appendChild(row);
      }
      const note = document.createElement('div'); note.className = 'text-[11px] text-[#5D6575] pt-1';
      note.textContent = 'Điểm tự động (' + (assessment.scoring_method || 'heuristic') + '), chờ giảng viên thẩm định.';
      list.appendChild(note);
      const pdfA = document.getElementById('rubricPdfLink');
      if (pdfA) {
        if (data.submission_id) { pdfA.href = '/api/student/export-pdf/' + encodeURIComponent(data.submission_id); pdfA.classList.remove('hidden'); }
        else { pdfA.classList.add('hidden'); }
      }
      modal.classList.remove('hidden');
    }
    function closeRubricModal() { document.getElementById('rubricResultModal').classList.add('hidden'); }
  </script>
</body>
</html>
"""

TEACHER_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Cổng Giảng viên &amp; Giám sát HITL | NCS Nguyễn Trọng Nhân</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap">
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <style>
    :root {
      --primary: #1F2537; --primary-600: #181D2C; --primary-50: #F1F3F7;
      --copper: #B4703E; --copper-50: #FBF4EE;
      --ink: #171B26; --muted: #5D6575; --line: #E4E7EC; --line-2: #EFF1F4;
      --bg: #F5F6F8; --card: #FFFFFF;
    }
    body { font-family: 'Be Vietnam Pro', system-ui, -apple-system, 'Segoe UI', sans-serif; background: var(--bg); color: var(--ink); -webkit-font-smoothing: antialiased; }
    .font-mono, code, pre { font-family: 'JetBrains Mono', 'Consolas', monospace; }
    .card { background: var(--card); border: 1px solid var(--line); border-radius: 14px; box-shadow: 0 1px 2px rgba(16,24,40,.04), 0 1px 3px rgba(16,24,40,.05); }
    .btn-primary { background: var(--primary); color: #fff; border: 1.5px solid var(--primary); border-radius: 10px; font-weight: 600; cursor: pointer; }
    .btn-primary:hover { background: var(--primary-600); }
    .btn-soft { background: #fff; color: var(--ink); border: 1.5px solid var(--line); border-radius: 10px; font-weight: 600; cursor: pointer; }
    .btn-soft:hover { background: var(--primary-50); }
    .nav-item { display: flex; align-items: center; gap: 10px; width: 100%; padding: 9px 12px; border-radius: 10px; font-size: 13px; font-weight: 600; color: var(--muted); transition: all .15s; text-align: left; cursor: pointer; }
    .nav-item:hover { background: var(--primary-50); color: var(--ink); }
    .nav-item.active { background: var(--primary); color: #fff; }
    .sidebar-collapsed { display: none !important; }
  </style>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
</head>
<body class="min-h-screen flex flex-col">
  <!-- Topbar -->
  <header class="bg-white border-b border-[#E4E7EC] px-3 sm:px-6 py-2.5 sm:py-3 flex flex-wrap items-center justify-between gap-3 sticky top-0 z-40">
    <div class="flex items-center gap-2.5 sm:gap-3">
      <button type="button" onclick="toggleTeacherSidebar()" title="Đóng / mở menu" class="w-9 h-9 rounded-lg border border-[#E4E7EC] bg-[#F5F6F8] hover:bg-[#DFE3EB] text-[#1F2537] flex items-center justify-center flex-shrink-0 transition cursor-pointer">
        <i class="fa-solid fa-bars text-sm"></i>
      </button>
      <div class="w-9 h-9 rounded-xl bg-[#1F2537] text-white flex items-center justify-center text-base flex-shrink-0">
        <i class="fa-solid fa-chalkboard-user"></i>
      </div>
      <div>
        <h1 class="text-[15px] font-bold text-[#171B26]">Cổng Giảng viên Sư phạm &amp; Giám sát HITL</h1>
        <p class="text-xs text-[#5D6575]">Đánh giá Năng lực Lập trình • <span id="whoami" class="font-semibold text-[#171B26]"></span></p>
      </div>
    </div>
    <div class="flex flex-wrap items-center gap-2">
      <a href="/api/teacher/export-spss" class="px-3 py-1.5 rounded-lg text-xs font-bold bg-[#1E7B52] hover:bg-[#176140] text-white flex items-center gap-1.5">
        <i class="fa-solid fa-file-csv"></i> Xuất SPSS (.csv)
      </a>
      <a href="/api/teacher/export-spss/codebook.csv" class="btn-soft px-3 py-1.5 text-xs">Codebook</a>
      <a href="/" class="btn-soft px-3 py-1.5 text-xs flex items-center gap-1.5"><i class="fa-solid fa-code text-[#B4703E]"></i> Web IDE</a>
      <button onclick="logout()" class="px-3 py-1.5 rounded-lg text-xs font-semibold text-[#D0372D] bg-[#FDEDEC] border border-[#F8CECB] hover:bg-[#FADBD8]">
        <i class="fa-solid fa-right-from-bracket"></i> Đăng xuất
      </button>
    </div>
  </header>

  <!-- App Shell: Left Sidebar + Main Content -->
  <div class="flex-1 flex flex-col lg:flex-row max-w-[1600px] w-full mx-auto">
    <aside id="teacherSidebar" class="w-full lg:w-60 bg-white border-b lg:border-b-0 lg:border-r border-[#E4E7EC] p-2.5 sm:p-3.5 flex lg:flex-col gap-1.5 overflow-x-auto flex-shrink-0">
      <div class="hidden lg:block px-3 py-1 text-[10.5px] font-bold text-[#98A0AE] uppercase tracking-wider">Giám sát &amp; Thẩm định</div>
      <button onclick="switchTeacherView('hitl')" data-view="hitl" class="nav-item active whitespace-nowrap w-auto lg:w-full"><i class="fa-solid fa-user-check w-4"></i> Hàng chờ HITL &amp; Log</button>
      <button onclick="switchTeacherView('care')" data-view="care" class="nav-item whitespace-nowrap w-auto lg:w-full"><i class="fa-solid fa-heart-pulse w-4"></i> Sổ Quan tâm (Care)</button>
      <div class="hidden lg:block px-3 pt-3 pb-1 text-[10.5px] font-bold text-[#98A0AE] uppercase tracking-wider">Nghiên cứu &amp; Lớp học</div>
      <button onclick="switchTeacherView('class')" data-view="class" class="nav-item whitespace-nowrap w-auto lg:w-full"><i class="fa-solid fa-users-rectangle w-4"></i> Báo cáo Lớp TN/ĐC</button>
      <button onclick="switchTeacherView('tasks')" data-view="tasks" class="nav-item whitespace-nowrap w-auto lg:w-full"><i class="fa-solid fa-book-open w-4"></i> Quản lý Bài tập</button>
      <button onclick="switchTeacherView('admin')" data-view="admin" class="nav-item whitespace-nowrap w-auto lg:w-full"><i class="fa-solid fa-sliders w-4"></i> Tài khoản, Kappa &amp; Xuất</button>
    </aside>

    <main class="flex-1 p-5 space-y-5 overflow-x-hidden">
      <!-- KPI Row -->
      <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3.5">
        <div class="card p-4"><span class="text-xs text-[#5D6575] font-medium">Tổng lượt nộp bài</span><p id="statTotalSubs" class="text-2xl font-bold text-[#171B26] mt-1">0</p></div>
        <div class="card p-4"><span class="text-xs text-[#5D6575] font-medium">Nhắc Test Biên</span><p id="statEdgeAlerts" class="text-2xl font-bold text-[#9A5A06] mt-1">0</p></div>
        <div class="card p-4"><span class="text-xs text-[#5D6575] font-medium">Cảnh báo Lệ thuộc AI</span><p id="statAiDepAlerts" class="text-2xl font-bold text-[#D0372D] mt-1">0</p></div>
        <div class="card p-4"><span class="text-xs text-[#5D6575] font-medium">Code Tracing Đạt</span><p id="statTracingCompleted" class="text-2xl font-bold text-[#1E7B52] mt-1">0</p></div>
        <div class="card p-4"><span class="text-xs text-[#5D6575] font-medium">Tương đồng AI TB</span><p id="statAvgAiSim" class="text-2xl font-bold text-[#1F2537] mt-1">0%</p></div>
      </div>

      <!-- VIEW 1: HITL & LOGS -->
      <section id="view-hitl" class="space-y-5">
        <div class="card p-5">
          <h2 class="text-sm font-bold text-[#171B26] mb-3 flex items-center gap-2"><i class="fa-solid fa-user-check text-[#B4703E]"></i> Hàng chờ Thẩm định Rubric (HITL)</h2>
          <div class="flex flex-wrap gap-2 text-xs mb-3">
            <select id="fCourse" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5"><option value="">Mọi học phần</option></select>
            <select id="fGroup" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5"><option value="">Mọi nhóm</option><option value="EXPERIMENTAL">Thực nghiệm (TN)</option><option value="CONTROL">Đối chứng (ĐC)</option></select>
            <select id="fTask" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5"><option value="">Mọi bài toán</option></select>
            <select id="fFlag" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
              <option value="">Mọi cờ</option><option value="ai_dependency">Phụ thuộc AI</option><option value="edge">Thiếu test biên</option>
              <option value="scaffolding">Bế tắc (giàn giáo)</option><option value="error">Lỗi chạy</option></select>
            <select id="fRole" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5"><option value="primary">Chờ người chấm chính</option><option value="secondary">Chờ người chấm độc lập</option><option value="">Tất cả bài nộp</option></select>
            <button onclick="loadQueue()" class="btn-primary px-3.5 py-1.5">Lọc</button>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs border-collapse">
              <thead><tr class="border-b border-[#E4E7EC] text-[#5D6575] text-[11px]">
                <th class="py-2 px-2">Mã SV</th><th class="py-2 px-2">Họ tên</th><th class="py-2 px-2">Nhóm</th><th class="py-2 px-2">Bài toán</th>
                <th class="py-2 px-2">Lần</th><th class="py-2 px-2">Trạng thái</th><th class="py-2 px-2">Cờ</th><th class="py-2 px-2">AI D1–D6</th>
                <th class="py-2 px-2">Đã chấm</th><th class="py-2 px-2"></th></tr></thead>
              <tbody id="queueBody"></tbody>
            </table>
          </div>
        </div>

        <div class="card p-5">
          <h2 class="text-sm font-bold text-[#171B26] mb-3 flex items-center gap-2"><i class="fa-solid fa-clock-rotate-left text-[#1F2537]"></i> Nhật ký Nộp bài, Telemetry &amp; Cảm xúc</h2>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs border-collapse">
              <thead><tr class="border-b border-[#E4E7EC] text-[#5D6575] text-[11px]">
                <th class="py-2 px-3">Mã SV</th><th class="py-2 px-3">Họ và Tên</th><th class="py-2 px-3">Nhóm</th><th class="py-2 px-3">Bài toán</th>
                <th class="py-2 px-3">Test chuẩn</th><th class="py-2 px-3">Test Biên</th><th class="py-2 px-3">AI Sim</th><th class="py-2 px-3">Tự gõ</th>
                <th class="py-2 px-3">Code Tracing</th><th class="py-2 px-3">Cảm xúc</th><th class="py-2 px-3">Rubric</th><th class="py-2 px-3">Thời gian</th><th class="py-2 px-3">PDF</th></tr></thead>
              <tbody id="subsTableBody"></tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- VIEW 2: CARE BOARD -->
      <section id="view-care" class="hidden space-y-5">
        <div class="card p-5">
          <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h2 class="text-sm font-bold text-[#171B26] flex items-center gap-2"><i class="fa-solid fa-heart-circle-exclamation text-[#D0372D]"></i> Sổ Quan tâm Sinh viên (Care Board)</h2>
            <div class="flex flex-wrap items-center gap-2 text-[11px]" id="careSummaryBadges"></div>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs border-collapse">
              <thead><tr class="border-b border-[#E4E7EC] text-[#5D6575] text-[11px]">
                <th class="py-2 px-2">Sinh viên</th><th class="py-2 px-2">Mức ưu tiên</th><th class="py-2 px-2">Lý do &amp; Tín hiệu</th>
                <th class="py-2 px-2">Check-in gần nhất</th><th class="py-2 px-2">Gợi ý can thiệp</th><th class="py-2 px-2">Hỗ trợ gần nhất</th><th class="py-2 px-2"></th>
              </tr></thead>
              <tbody id="careBoardBody"></tbody>
            </table>
          </div>
          <div id="careNoteBox" class="hidden mt-4 p-3.5 rounded-xl bg-[#F5F6F8] border border-[#E4E7EC] text-xs space-y-2">
            <div class="flex items-center justify-between">
              <span class="font-bold text-[#1F2537]">Ghi nhận hỗ trợ cho: <span id="careTargetName" class="text-[#B4703E]"></span></span>
              <button onclick="document.getElementById('careNoteBox').classList.add('hidden')" class="text-[#5D6575] hover:text-[#171B26]"><i class="fa-solid fa-xmark"></i></button>
            </div>
            <div class="flex flex-wrap gap-2">
              <select id="careKind" class="bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5"></select>
              <input id="careNoteText" type="text" maxlength="500" placeholder="Nội dung đã trao đổi / hỗ trợ sinh viên..." class="flex-1 min-w-[220px] bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
              <button onclick="submitCareNote()" class="btn-primary px-3.5 py-1.5">Lưu sổ quan tâm</button>
            </div>
            <span id="careMsg" class="text-[11px] font-semibold text-[#1E7B52]"></span>
          </div>
        </div>
      </section>

      <!-- VIEW 3: CLASS REPORT TN/ĐC -->
      <section id="view-class" class="hidden space-y-5">
        <div class="card p-5">
          <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h2 class="text-sm font-bold text-[#171B26] flex items-center gap-2"><i class="fa-solid fa-users-rectangle text-[#1F2537]"></i> Báo cáo Tổng hợp Lớp &amp; So sánh TN/ĐC</h2>
            <div class="flex items-center gap-2 text-xs">
              <select id="crCourse" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5"><option value="">Mọi học phần</option></select>
              <button onclick="loadClassReport()" class="btn-primary px-3 py-1.5">Cập nhật</button>
              <a href="/api/teacher/class-report.csv" class="btn-soft px-3 py-1.5">Xuất CSV Lớp</a>
              <a href="/api/teacher/class-report.pdf" target="_blank" class="btn-soft px-3 py-1.5 text-[#D0372D] font-semibold"><i class="fa-solid fa-file-pdf mr-1"></i>Xuất PDF Lớp</a>
            </div>
          </div>
          <div id="classSummaryCards" class="grid grid-cols-1 md:grid-cols-2 gap-3 mb-4 text-xs"></div>
          <div class="mb-4 bg-[#F5F6F8] border border-[#E4E7EC] rounded-xl p-3.5">
            <div class="text-xs font-bold text-[#1F2537] mb-2">Biểu đồ So sánh Thực nghiệm (TN) vs Đối chứng (ĐC)</div>
            <canvas id="classTnDcChart" height="90"></canvas>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs border-collapse">
              <thead><tr class="border-b border-[#E4E7EC] text-[#5D6575] text-[11px]">
                <th class="py-2 px-2">Sinh viên</th><th class="py-2 px-2">Nhóm</th><th class="py-2 px-2">Lượt nộp</th><th class="py-2 px-2">Bài đạt</th>
                <th class="py-2 px-2">Test biên TB</th><th class="py-2 px-2">Rubric TB</th><th class="py-2 px-2">Xếp loại</th><th class="py-2 px-2">Nhận xét tổng hợp</th>
              </tr></thead>
              <tbody id="classReportBody"></tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- VIEW 4: ADMIN, KAPPA & EXPORTS -->
      <section id="view-tasks" class="hidden space-y-5">
        <div class="card p-5 text-xs space-y-3">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-bold text-[#171B26] flex items-center gap-2"><i class="fa-solid fa-book-open text-[#1F2537]"></i> Danh sách Bài toán Lập trình</h2>
            <button onclick="loadTeacherTasks()" class="btn-soft px-3 py-1">Làm mới</button>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
              <thead>
                <tr class="text-[#5D6575] border-b border-[#E4E7EC]">
                  <th class="py-2 pr-3">Tên bài toán / Mã</th>
                  <th class="py-2 pr-3">Chủ đề &amp; Độ khó</th>
                  <th class="py-2 pr-3">Chế độ I/O</th>
                  <th class="py-2 pr-3">Test (Công khai/Ẩn)</th>
                  <th class="py-2 text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody id="teacherTasksBody"></tbody>
            </table>
          </div>
        </div>

        <div id="taskFormCard" class="card p-5 text-xs space-y-3">
          <div class="flex items-center justify-between">
            <h2 id="ntFormHeading" class="text-sm font-bold text-[#171B26] flex items-center gap-2"><i class="fa-solid fa-code-branch text-[#B4703E]"></i> Thêm Bài toán Mới</h2>
            <button id="ntCancelEditBtn" onclick="resetTaskForm()" class="hidden btn-soft px-3 py-1">Hủy chỉnh sửa</button>
          </div>
          <input type="hidden" id="ntEditId" value="">
          <div class="grid md:grid-cols-4 gap-2">
            <input id="ntTitle" placeholder="Tên bài toán (vd: Tìm số lớn nhất)" class="md:col-span-2 bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
            <input id="ntCat" placeholder="Chủ đề (vd: Mảng &amp; Chuỗi)" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
            <select id="ntDiff" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
              <option value="Easy">Easy</option><option value="Medium" selected>Medium</option><option value="Hard">Hard</option>
            </select>
          </div>
          <div class="grid md:grid-cols-4 gap-2">
            <input id="ntFn" placeholder="Tên hàm (vd: solve hoặc main)" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 font-mono">
            <select id="ntIoMode" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
              <option value="function" selected>Chế độ Hàm (Function)</option>
              <option value="stdio">Thi đấu (STDIN/STDOUT)</option>
            </select>
            <input id="ntIn" placeholder="Đầu vào (vd: nums: List[int])" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 font-mono">
            <input id="ntOut" placeholder="Đầu ra (vd: int)" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 font-mono">
          </div>
          <textarea id="ntDesc" rows="4" placeholder="Mô tả đề bài (hỗ trợ Markdown &amp; mô tả Dữ liệu vào theo dòng)..." class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5"></textarea>
          <input id="ntConstraints" placeholder="Ràng buộc (vd: 1 <= N <= 10^5)" class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 font-mono">
          <div class="grid md:grid-cols-2 gap-2">
            <textarea id="ntBoiler" rows="4" placeholder="Mã mẫu Python (def solve(nums): ...)" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 font-mono"></textarea>
            <textarea id="ntRef" rows="4" placeholder="Lời giải mẫu Python (dùng kiểm định test biên)" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 font-mono"></textarea>
          </div>
          <div class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-xl p-3 space-y-2">
            <div class="flex items-center justify-between">
              <span class="font-bold text-[#1F2537]">Bộ Test Chuẩn (nhập trực quan theo dòng thi đấu hoặc JSON)</span>
              <span class="text-[11px] text-[#5D6575]">Cần tối thiểu 2 test</span>
            </div>
            <div class="grid md:grid-cols-12 gap-2">
              <textarea id="tcBuilderIn" rows="2" placeholder="Đầu vào (vd: 1 2 3&#10;4 hoặc stdin nhiều dòng)" class="md:col-span-5 bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 font-mono"></textarea>
              <input id="tcBuilderExp" placeholder="Kết quả mong đợi (vd: 10)" class="md:col-span-3 bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 font-mono">
              <input id="tcBuilderDesc" placeholder="Mô tả test" class="md:col-span-4 bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
            </div>
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex items-center gap-4">
                <label class="inline-flex items-center gap-1.5 cursor-pointer"><input id="tcBuilderHidden" type="checkbox"> <span>Test ẩn</span></label>
                <label class="inline-flex items-center gap-1.5 cursor-pointer"><input id="tcBuilderComplexity" type="checkbox"> <span>Test hiệu năng</span></label>
              </div>
              <button type="button" onclick="addTeacherTestCase()" class="btn-soft px-3 py-1">+ Thêm Test</button>
            </div>
            <div id="teacherTestCasesList" class="space-y-1.5"></div>
            <details class="pt-1">
              <summary class="text-[11px] text-[#5D6575] cursor-pointer select-none">Xem / Chỉnh sửa JSON test nâng cao</summary>
              <textarea id="ntTests" rows="3" placeholder='JSON test chuẩn (>=2 test)' class="mt-1.5 w-full bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 font-mono"></textarea>
            </details>
          </div>
          <div class="flex items-center justify-between">
            <span id="ntMsg" class="text-[#1E7B52] font-semibold"></span>
            <button id="ntSubmitBtn" onclick="saveTeacherTask()" class="btn-primary px-4 py-1.5">Thêm bài toán</button>
          </div>
        </div>
      </section>

      <section id="view-admin" class="hidden space-y-5">
        <div class="card p-5">
          <div class="flex items-center justify-between mb-3">
            <h2 class="text-sm font-bold text-[#171B26] flex items-center gap-2"><i class="fa-solid fa-scale-balanced text-[#1F2537]"></i> Độ tin cậy giữa người chấm (Inter-rater Kappa)</h2>
            <button onclick="loadAgreement()" class="btn-soft text-xs px-3 py-1">Tính lại</button>
          </div>
          <div id="agreementBox" class="text-xs text-[#353B48]"></div>
        </div>

        <div class="card p-5 text-xs space-y-3">
          <h2 class="text-sm font-bold text-[#171B26]">Xuất Dữ liệu Nghiên cứu Thực nghiệm (Ẩn danh &amp; Theo Consent)</h2>
          <div class="flex flex-wrap gap-2">
            <a href="/api/teacher/export-spss" class="btn-primary px-3.5 py-2">Bài nộp SPSS (.csv)</a>
            <a href="/api/teacher/export-spss/codebook.csv" class="btn-soft px-3.5 py-2">Codebook (.csv)</a>
            <a href="/api/teacher/export-checkins.csv" class="btn-soft px-3.5 py-2">Check-in Cảm xúc (.csv)</a>
            <a href="/api/teacher/export-survey.csv" class="btn-soft px-3.5 py-2">Khảo sát 3 đợt T0–T2 (.csv)</a>
            <a href="/api/teacher/class-report.csv" class="btn-soft px-3.5 py-2">Tổng hợp Lớp (.csv)</a>
          </div>
        </div>

        <div class="card p-5 text-xs space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 class="text-sm font-bold text-[#171B26] flex items-center gap-2"><i class="fa-solid fa-flask text-[#B4703E]"></i> Quản lý Học phần &amp; Phân nhóm Thực nghiệm (TN / ĐC)</h2>
            <button onclick="loadStudyCourses()" class="btn-soft text-xs px-3 py-1">Làm mới</button>
          </div>
          <div class="grid md:grid-cols-2 gap-4">
            <div class="space-y-2 bg-[#F5F6F8] p-3.5 rounded-xl border border-[#E4E7EC]">
              <div class="font-bold text-[#1F2537]">1. Tạo Học phần mới</div>
              <div class="grid grid-cols-2 gap-2">
                <input id="courseCode" placeholder="Mã HP (vd: SPTH2026)" class="bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
                <input id="courseTerm" placeholder="Học kỳ (vd: HK1-2026)" class="bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
              </div>
              <input id="courseName" placeholder="Tên học phần (vd: Cấu trúc dữ liệu &amp; Giải thuật)" class="w-full bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
              <div class="flex items-center justify-between gap-2">
                <span id="courseMsg" class="text-[#1E7B52] font-semibold"></span>
                <button onclick="createStudyCourse()" class="btn-primary px-3.5 py-1.5">Tạo học phần</button>
              </div>
            </div>
            <div class="space-y-2 bg-[#F5F6F8] p-3.5 rounded-xl border border-[#E4E7EC]">
              <div class="font-bold text-[#1F2537]">2. Phân nhóm Ngẫu nhiên Cân bằng (TN / ĐC)</div>
              <div class="grid grid-cols-3 gap-2">
                <select id="studyCourseSelect" onchange="loadStudyEnrollments()" class="col-span-2 bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5"></select>
                <input id="studyRound" type="number" min="1" value="1" placeholder="Vòng" class="bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
              </div>
              <textarea id="studyUserIds" rows="2" placeholder="Nhập danh sách mã SV (cách nhau bởi dấu phẩy hoặc xuống dòng)" class="w-full bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 font-mono"></textarea>
              <div class="flex items-center justify-between gap-2">
                <span id="assignMsg" class="text-[#1E7B52] font-semibold"></span>
                <button onclick="autoAssignGroups()" class="btn-primary px-3.5 py-1.5">Chia nhóm TN / ĐC</button>
              </div>
            </div>
          </div>
          <div id="studyEnrollmentsBox" class="overflow-x-auto"></div>
        </div>

        <div class="card p-5 text-xs">
          <h2 class="text-sm font-bold text-[#171B26] mb-3 flex items-center gap-2"><i class="fa-solid fa-users text-[#1E7B52]"></i> Quản lý Tài khoản Sinh viên</h2>
          <div class="grid md:grid-cols-2 gap-4">
            <div class="space-y-2">
              <input id="newUser" placeholder="Mã sinh viên (tên đăng nhập)" class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-3 py-2">
              <input id="newName" placeholder="Họ và tên" class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-3 py-2">
              <button onclick="createStudent()" class="btn-primary px-3.5 py-2">Tạo tài khoản</button>
            </div>
            <div class="space-y-2">
              <textarea id="csvImport" rows="4" placeholder="username,full_name (mỗi dòng một sinh viên)" class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-3 py-2 font-mono"></textarea>
              <button onclick="importStudents()" class="btn-soft px-3.5 py-2">Nhập danh sách CSV</button>
            </div>
          </div>
          <p class="text-[#5D6575] mt-2">Mật khẩu tạm thời chỉ hiển thị MỘT lần dưới đây – hãy chuyển cho sinh viên qua kênh an toàn.</p>
          <pre id="accountResult" class="mt-2 bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg p-2.5 text-[#1E7B52] whitespace-pre-wrap"></pre>
        </div>
      </section>
    </main>
  </div>

  <!-- Detail + review modal -->
  <div id="detailModal" class="fixed inset-0 bg-[#171B26]/50 backdrop-blur-[2px] z-50 hidden flex items-start justify-center p-4 overflow-y-auto">
    <div class="bg-white border border-[#E4E7EC] rounded-2xl max-w-5xl w-full p-6 my-6 text-xs shadow-xl">
      <div class="flex items-center justify-between border-b border-[#EFF1F4] pb-3 mb-3 gap-2">
        <h3 id="dTitle" class="text-sm font-bold text-[#171B26]"></h3>
        <div class="flex items-center gap-2">
          <a id="dStudentPdfLink" href="#" target="_blank" class="btn-soft px-2.5 py-1 text-[11px] text-[#D0372D] font-semibold"><i class="fa-solid fa-file-pdf mr-1"></i>PDF Hồ sơ 6D</a>
          <button onclick="closeDetail()" class="text-[#5D6575] hover:text-[#171B26]"><i class="fa-solid fa-xmark text-base"></i></button>
        </div>
      </div>
      <div id="dBody" class="space-y-3"></div>
      <div class="mt-4 border-t border-[#EFF1F4] pt-3 bg-[#F5F6F8] p-3.5 rounded-xl">
        <h4 class="font-bold text-[#1F2537] mb-2 flex items-center gap-1.5"><i class="fa-solid fa-paper-plane text-[#B4703E]"></i>Giao Nhiệm vụ Luyện tập Thích ứng (Adaptive Assignment)</h4>
        <div class="grid sm:grid-cols-3 gap-2 mb-2">
          <select id="adaptActionType" class="bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
            <option value="edge_case_drill">Luyện tập Thiết kế Test Biên</option>
            <option value="code_tracing_drill">Luyện tập Code Tracing</option>
            <option value="algorithm_practice">Thực hành Tư duy Thuật toán</option>
            <option value="scaffolding_support">Hỗ trợ Giàn giáo Gợi ý</option>
          </select>
          <input id="adaptReason" placeholder="Lý do / hướng dẫn cho sinh viên..." class="sm:col-span-2 bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5">
        </div>
        <div class="flex items-center justify-between">
          <span id="adaptMsg" class="text-[#1E7B52] font-semibold"></span>
          <button onclick="assignAdaptiveForCurrentStudent()" class="btn-soft px-3.5 py-1.5">Giao nhiệm vụ</button>
        </div>
      </div>
      <div class="mt-4 border-t border-[#EFF1F4] pt-3">
        <h4 class="font-bold text-[#9A5A06] mb-2">Phiếu thẩm định của giảng viên (điểm AI được giữ nguyên)</h4>
        <div class="flex flex-wrap gap-3 items-center mb-2">
          <label>Vai trò: <select id="rRole" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1"><option value="primary">Người chấm chính</option><option value="secondary">Người chấm độc lập</option></select></label>
          <label>Quyết định: <select id="rDecision" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1"><option value="accept">Chấp nhận điểm AI</option><option value="adjust">Điều chỉnh điểm</option><option value="reject">Bác bỏ đánh giá AI</option></select></label>
        </div>
        <div id="rScores" class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-2 mb-2"></div>
        <textarea id="rReason" rows="3" placeholder="Nhận xét / lý do (bắt buộc khi điều chỉnh hoặc bác bỏ)" class="w-full bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2.5 py-1.5"></textarea>
        <div class="flex justify-between items-center mt-2">
          <span id="rMsg" class="text-[#1E7B52] font-semibold"></span>
          <button onclick="submitReview()" class="btn-primary px-4 py-1.5">Lưu thẩm định</button>
        </div>
      </div>
    </div>
  </div>

  <script>
/*__COMMON_JS__*/
    const DOMAINS = ['D1','D2','D3','D4','D5','D6'];
    let currentDetail = null, careTargetStudentId = null;
    function pct(v){ return (v === null || v === undefined) ? '—' : Math.round(v * 100) + '%'; }
    function groupLabel(g){ return g === 'CONTROL' ? 'ĐC' : (g === 'EXPERIMENTAL' ? 'TN' : '—'); }

    function toggleTeacherSidebar() {
      const sb = document.getElementById('teacherSidebar');
      const collapsed = sb.classList.toggle('sidebar-collapsed');
      try { localStorage.setItem('pe_tch_sb_collapsed', collapsed ? '1' : '0'); } catch(e) {}
    }
    (function(){ try { if (localStorage.getItem('pe_tch_sb_collapsed') === '1') document.getElementById('teacherSidebar').classList.add('sidebar-collapsed'); } catch(e) {} })();

    function switchTeacherView(view) {
      ['hitl', 'care', 'class', 'tasks', 'admin'].forEach(v => document.getElementById('view-' + v).classList.toggle('hidden', v !== view));
      document.querySelectorAll('[data-view]').forEach(b => b.classList.toggle('active', b.dataset.view === view));
      if (view === 'care') loadCareBoard();
      if (view === 'class') loadClassReport();
      if (view === 'tasks') loadTeacherTasks();
      if (view === 'admin') { loadAgreement(); loadStudyCourses(); }
    }

    async function init(){
      const me = await (await api('/api/auth/me')).json();
      document.getElementById('whoami').textContent = (me.full_name || me.username) + ' (' + me.role + ')';
      try {
        const courses = await (await api('/api/study/courses')).json();
        ['fCourse', 'crCourse'].forEach(id => {
          const sel = document.getElementById(id);
          courses.forEach(c => { const o = document.createElement('option'); o.value = c.id; o.textContent = c.code + ' – ' + c.name; sel.appendChild(o); });
        });
      } catch(e) {}
      const tasks = await (await api('/api/tasks')).json();
      const ts = document.getElementById('fTask');
      tasks.forEach(t => { const o = document.createElement('option'); o.value = t.id; o.textContent = t.title; ts.appendChild(o); });
      loadStats(); loadQueue(); loadAgreement(); loadCareBoard();
    }

    async function loadCareBoard() {
      const d = await (await api('/api/teacher/care-board')).json();
      const sum = d.summary || {};
      document.getElementById('careSummaryBadges').innerHTML = `
        <span class="px-2.5 py-0.5 rounded-full bg-[#FDEDEC] text-[#D0372D] font-bold">Cần quan tâm ngay: ${esc(sum.red || 0)}</span>
        <span class="px-2.5 py-0.5 rounded-full bg-[#FFF4E0] text-[#9A5A06] font-bold">Theo dõi: ${esc(sum.amber || 0)}</span>
        <span class="px-2.5 py-0.5 rounded-full bg-[#E6F4EC] text-[#1E7B52] font-bold">Ổn định: ${esc(sum.green || 0)}</span>
        <span class="px-2.5 py-0.5 rounded-full bg-[#F1F3F7] text-[#1F2537] font-semibold">Đã hỗ trợ (7 ngày): ${esc(sum.cared || 0)}/${esc(sum.total || 0)}</span>`;
      const sel = document.getElementById('careKind'); sel.innerHTML = '';
      Object.entries(d.care_kinds || {}).forEach(([k, v]) => { const o = document.createElement('option'); o.value = k; o.textContent = v; sel.appendChild(o); });
      const tbody = document.getElementById('careBoardBody'); tbody.innerHTML = '';
      if (!d.rows || !d.rows.length) { tbody.innerHTML = '<tr><td colspan="7" class="text-center py-4 text-[#5D6575] italic">Chưa có sinh viên nào.</td></tr>'; return; }
      d.rows.forEach(r => {
        const badge = r.level === 'red' ? 'bg-[#FDEDEC] text-[#D0372D]' : (r.level === 'amber' ? 'bg-[#FFF4E0] text-[#9A5A06]' : 'bg-[#E6F4EC] text-[#1E7B52]');
        const whyHtml = (r.why && r.why.length) ? r.why.map(w => '<div>• ' + esc(w) + '</div>').join('') : '<span class="text-[#98A0AE]">Không có cảnh báo</span>';
        const chkHtml = r.latest_checkin ? (esc(r.latest_checkin.mood_emoji) + ' ' + esc(r.latest_checkin.mood_label) + (r.latest_checkin.difficulty_label ? ' (' + esc(r.latest_checkin.difficulty_label) + ')' : '')) : '—';
        const noteHtml = r.latest_note ? ('<div><b>' + esc(r.latest_note.kind_label) + '</b></div><div class="text-[#5D6575]">' + esc(r.latest_note.note) + '</div>') : '—';
        const tr = document.createElement('tr'); tr.className = 'border-b border-[#EFF1F4] hover:bg-[#F5F6F8] align-top';
        tr.innerHTML = `
          <td class="py-2.5 px-2"><div class="font-semibold text-[#171B26]">${esc(r.full_name)}</div><div class="text-[10px] text-[#5D6575]">${esc(r.username)}</div></td>
          <td class="py-2.5 px-2"><span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${badge}">${esc(r.level_label)}</span><div class="text-[10px] text-[#5D6575] mt-0.5">${esc(r.points)} đ</div></td>
          <td class="py-2.5 px-2 text-[11px] text-[#353B48]">${whyHtml}</td>
          <td class="py-2.5 px-2 text-[11px]">${chkHtml}</td>
          <td class="py-2.5 px-2 text-[11px] text-[#1F2537] max-w-[220px]">${esc(r.tip)}</td>
          <td class="py-2.5 px-2 text-[11px]">${noteHtml}</td>
          <td class="py-2.5 px-2"><button class="btn-primary px-2.5 py-1 text-[11px] care-open-btn">Ghi nhận</button></td>`;
        tr.querySelector('.care-open-btn').onclick = () => openCareNoteBox(r.student_id, r.full_name);
        tbody.appendChild(tr);
      });
    }
    function openCareNoteBox(studentId, fullName) {
      careTargetStudentId = studentId; document.getElementById('careTargetName').textContent = fullName;
      document.getElementById('careNoteText').value = ''; document.getElementById('careMsg').textContent = '';
      document.getElementById('careNoteBox').classList.remove('hidden');
    }
    async function submitCareNote() {
      if (!careTargetStudentId) return;
      const r = await api('/api/teacher/care-notes', {method: 'POST', body: {student_id: careTargetStudentId, kind: document.getElementById('careKind').value, note: document.getElementById('careNoteText').value.trim()}});
      const d = await r.json();
      document.getElementById('careMsg').textContent = r.ok ? '✓ Đã lưu vào sổ quan tâm.' : (typeof d.detail === 'string' ? d.detail : 'Dữ liệu không hợp lệ');
      if (r.ok) loadCareBoard();
    }

    async function loadClassReport() {
      const cid = document.getElementById('crCourse').value;
      const url = '/api/teacher/class-report' + (cid ? ('?course_id=' + encodeURIComponent(cid)) : '');
      const d = await (await api(url)).json();
      const s = d.summary || {};
      const card = (title, g, cls) => `<div class="p-3.5 rounded-xl bg-[#F5F6F8] border border-[#E4E7EC]">
        <div class="font-bold ${cls} mb-1">${title} (${esc(g.students_count)} SV)</div>
        <div>Lượt nộp: <b>${esc(g.submissions_count)}</b> • Rubric TB: <b>${esc(g.avg_rubric_score ?? '—')}</b> • Test chuẩn TB: <b>${pct(g.avg_tests_passed_ratio)}</b> • Test biên TB: <b>${esc(g.avg_edge_tests ?? '—')}</b></div>
      </div>`;
      document.getElementById('classSummaryCards').innerHTML = card('Nhóm Thực nghiệm (TN)', s.experimental || {}, 'text-[#1E7B52]') + card('Nhóm Đối chứng (ĐC)', s.control || {}, 'text-[#1F2537]');
      renderClassChart(s);
      const tb = document.getElementById('classReportBody'); tb.innerHTML = '';
      if (!(d.rows || []).length) { tb.innerHTML = '<tr><td colspan="8" class="text-center py-4 text-[#5D6575] italic">Chưa có dữ liệu lớp.</td></tr>'; return; }
      d.rows.forEach(r => {
        const tr = document.createElement('tr'); tr.className = 'border-b border-[#EFF1F4] hover:bg-[#F5F6F8]';
        tr.innerHTML = `<td class="py-2 px-2 font-semibold">${esc(r.full_name)} <span class="text-[#5D6575] font-normal">(${esc(r.username)})</span></td>
          <td class="py-2 px-2">${esc(groupLabel(r.study_group))}</td><td class="py-2 px-2 font-mono">${esc(r.submissions_count)}</td>
          <td class="py-2 px-2 font-mono">${esc(r.tasks_passed)}</td><td class="py-2 px-2 font-mono">${esc(r.avg_edge_tests)}</td>
          <td class="py-2 px-2 font-mono font-bold">${esc(r.avg_rubric_score ?? '—')}</td>
          <td class="py-2 px-2"><span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#F1F3F7] text-[#1F2537]">${esc((r.rank||{}).label||'—')}</span></td>
          <td class="py-2 px-2 text-[11px] text-[#353B48]">${esc(r.comment)}</td>`;
        tb.appendChild(tr);
      });
    }

    let classChartInst = null;
    function renderClassChart(s) {
      const ctx = document.getElementById('classTnDcChart');
      if (!ctx || typeof Chart === 'undefined') return;
      const exp = (s && s.experimental) || {}, ctrl = (s && s.control) || {};
      const dataExp = [exp.avg_rubric_score || 0, Math.round((exp.avg_tests_passed_ratio || 0) * 400) / 100, exp.avg_edge_tests || 0];
      const dataCtrl = [ctrl.avg_rubric_score || 0, Math.round((ctrl.avg_tests_passed_ratio || 0) * 400) / 100, ctrl.avg_edge_tests || 0];
      if (classChartInst) classChartInst.destroy();
      classChartInst = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: ['Rubric TB (thang 4)', 'Test chuẩn TB (quy thang 4)', 'Số Test biên TB'],
          datasets: [
            { label: 'Thực nghiệm (TN)', data: dataExp, backgroundColor: '#1E7B52', borderRadius: 6 },
            { label: 'Đối chứng (ĐC)', data: dataCtrl, backgroundColor: '#1F2537', borderRadius: 6 }
          ]
        },
        options: { responsive: true, scales: { y: { beginAtZero: true } } }
      });
    }

    async function loadStats() {
      const data = await (await api('/api/teacher/summary')).json();
      document.getElementById('statTotalSubs').textContent = data.total_submissions;
      document.getElementById('statEdgeAlerts').textContent = data.edge_rule_triggers_count;
      document.getElementById('statAiDepAlerts').textContent = data.ai_dependency_alerts_count || 0;
      document.getElementById('statTracingCompleted').textContent = data.code_tracing_passed_count || 0;
      document.getElementById('statAvgAiSim').textContent = (data.average_ai_similarity_percent || 0) + '%';
      const tbody = document.getElementById('subsTableBody'); tbody.innerHTML = '';
      if (!data.recent_submissions.length) { tbody.innerHTML = '<tr><td colspan="13" class="text-center py-4 text-[#5D6575] italic">Chưa có lượt nộp bài nào.</td></tr>'; return; }
      data.recent_submissions.forEach(s => {
        const tr = document.createElement('tr'); tr.className = 'border-b border-[#EFF1F4] hover:bg-[#F5F6F8]';
        const affect = s.affective_state === 'FRUSTRATED_STUCK' ? '<span class="px-2 py-0.5 rounded-full text-[10px] bg-[#FDEDEC] text-[#D0372D] font-bold">Nản chí</span>'
          : (s.affective_state === 'CONFUSED_STRUGGLING' ? '<span class="px-2 py-0.5 rounded-full text-[10px] bg-[#FFF4E0] text-[#9A5A06] font-bold">Bối rối</span>'
          : '<span class="px-2 py-0.5 rounded-full text-[10px] bg-[#E6F4EC] text-[#1E7B52] font-bold">Flow</span>');
        const selfEdit = s.student_self_edit_ratio === null ? '—' : esc(s.student_self_edit_ratio) + '%';
        tr.innerHTML = `
          <td class="py-2.5 px-3 font-mono text-[#5D6575]">${esc(s.student_id)}</td>
          <td class="py-2.5 px-3 font-semibold text-[#171B26]">${esc(s.student_name)}</td>
          <td class="py-2.5 px-3">${esc(groupLabel(s.study_group))}</td>
          <td class="py-2.5 px-3 text-[#353B48] max-w-[160px] truncate">${esc(s.task_title)}</td>
          <td class="py-2.5 px-3 font-mono font-semibold ${s.test_cases_passed_ratio >= 1.0 ? 'text-[#1E7B52]' : 'text-[#9A5A06]'}">${esc(Math.round(s.test_cases_passed_ratio * 100))}%</td>
          <td class="py-2.5 px-3 font-mono font-bold ${s.custom_edge_tests_created >= 2 ? 'text-[#1E7B52]' : 'text-[#D0372D]'}">${esc(s.custom_edge_tests_created)}</td>
          <td class="py-2.5 px-3 font-mono ${s.ai_similarity > 85 ? 'text-[#D0372D] font-bold' : 'text-[#5D6575]'}">${esc(s.ai_similarity)}%</td>
          <td class="py-2.5 px-3 font-mono">${selfEdit}</td>
          <td class="py-2.5 px-3">${s.code_tracing_passed ? '<span class="px-2 py-0.5 rounded-full text-[10px] bg-[#E6F4EC] text-[#1E7B52] font-bold">✓ ĐẠT</span>' : '<span class="text-[#98A0AE]">—</span>'}</td>
          <td class="py-2.5 px-3">${affect}</td>
          <td class="py-2.5 px-3"><span class="px-2 py-0.5 rounded-full text-[10px] bg-[#F1F3F7] text-[#1F2537] font-bold">${esc(s.tier)}</span></td>
          <td class="py-2.5 px-3 text-[#5D6575] font-mono text-[11px]">${esc(s.created_at)}</td>
          <td class="py-2.5 px-3"><a class="text-[#1F2537] font-semibold underline" target="_blank" href="/api/teacher/export-pdf/${encodeURIComponent(s.id)}">PDF</a></td>`;
        tbody.appendChild(tr);
      });
    }

    async function loadQueue(){
      const p = new URLSearchParams();
      const c = document.getElementById('fCourse').value, g = document.getElementById('fGroup').value,
            t = document.getElementById('fTask').value, f = document.getElementById('fFlag').value, r = document.getElementById('fRole').value;
      if (c) p.set('course_id', c); if (g) p.set('study_group', g); if (t) p.set('task_id', t); if (f) p.set('flag', f); if (r) p.set('pending_for', r);
      const rows = await (await api('/api/teacher/submissions?' + p.toString())).json();
      const tb = document.getElementById('queueBody'); tb.innerHTML = '';
      if (!rows.length) { tb.innerHTML = '<tr><td colspan="10" class="py-3 text-center text-[#5D6575] italic">Không có bài nộp phù hợp.</td></tr>'; return; }
      rows.forEach(s => {
        const tr = document.createElement('tr'); tr.className = 'border-b border-[#EFF1F4] hover:bg-[#F5F6F8]';
        const sc = DOMAINS.map(d => esc(s.ai_scores[d] === undefined ? '—' : s.ai_scores[d])).join(' / ');
        tr.innerHTML = `<td class="py-2 px-2 font-mono text-[#5D6575]">${esc(s.student_id)}</td><td class="py-2 px-2 font-semibold">${esc(s.student_name)}</td>
          <td class="py-2 px-2">${esc(groupLabel(s.study_group))}</td><td class="py-2 px-2 max-w-[180px] truncate">${esc(s.task_title)}</td>
          <td class="py-2 px-2">${esc(s.attempt_number)}</td><td class="py-2 px-2">${esc(s.status)}</td>
          <td class="py-2 px-2 text-[#9A5A06]">${esc((s.flags || []).join(', '))}</td><td class="py-2 px-2 font-mono">${sc}</td>
          <td class="py-2 px-2">${s.reviewed_primary ? 'Chính ✓' : ''} ${s.reviewed_secondary ? 'Độc lập ✓' : ''}</td>
          <td class="py-2 px-2"><button class="btn-primary px-2.5 py-1 text-[11px]" data-id="${esc(s.id)}">Xem &amp; chấm</button></td>`;
        tr.querySelector('button').onclick = () => openDetail(s.id);
        tb.appendChild(tr);
      });
    }

    function section(title, html){ return '<div class="bg-[#F5F6F8] rounded-xl p-3.5 border border-[#E4E7EC]"><div class="font-bold text-[#171B26] mb-1.5">' + esc(title) + '</div>' + html + '</div>'; }
    async function openDetail(id){
      const r = await api('/api/teacher/submissions/' + encodeURIComponent(id));
      if (!r.ok) { alert('Không tải được bài nộp'); return; }
      const d = await r.json(); currentDetail = d;
      let lmHtml = '<i>Đang tải...</i>';
      try {
        const lm = await (await api('/api/teacher/learner-model/' + encodeURIComponent(d.student_id))).json();
        lmHtml = '<div class="grid grid-cols-2 md:grid-cols-3 gap-2">' + (lm.dimensions || []).map(x => `<div class="bg-white p-2 rounded-lg border border-[#E4E7EC]"><div class="text-[10px] text-[#5D6575]">${esc(x.name)}</div><div class="font-bold">${esc(x.score ?? '—')} (${esc(x.level)})</div></div>`).join('') + '</div>';
      } catch(e) { lmHtml = '<i>Không tải được mô hình 6D</i>'; }
      document.getElementById('dTitle').textContent = d.student_id + ' – ' + d.student_name + ' • ' + d.task_title + ' (lần ' + d.attempt_number + ')';
      const spdf = document.getElementById('dStudentPdfLink');
      if (spdf) spdf.href = '/api/teacher/student-report/' + encodeURIComponent(d.student_id) + '.pdf';
      const ex = d.execution || {};
      const tests = (ex.standard_results || []).map(t => '<div>' + (t.hidden ? 'Test ẩn' : 'Test') + ' #' + esc(t.test_index) + ': ' + (t.passed ? '✓' : '✗') +
        (t.hidden ? '' : ' in=' + esc(JSON.stringify(t.input_args)) + ' exp=' + esc(JSON.stringify(t.expected_output)) + ' got=' + esc(JSON.stringify(t.actual_output))) +
        (t.error_message ? ' <span class="text-[#D0372D]">' + esc(t.error_message) + '</span>' : '') + '</div>').join('') || esc(ex.message || '');
      const edges = (ex.edge_results || []).map(t => '<div>[Biên] #' + esc(t.test_index) + ' ' + esc(t.edge_description) + ': in=' + esc(JSON.stringify(t.input_args)) +
        ' khai báo=' + esc(JSON.stringify(t.expected_output)) + ' • hợp lệ=' + esc(t.input_valid) + ' • kỳ vọng đúng=' + esc(t.expected_verified) +
        ' • được tính=' + esc(t.counted) + ' • mã SV ' + (t.passed ? '✓' : '✗') + '</div>').join('') || '<i>Không có</i>';
      const ai = d.ai_rubric || {};
      const rub = DOMAINS.map(k => '<tr><td class="pr-2 font-bold">' + esc(k) + '</td><td class="pr-2">' + esc((ai.labels || {})[k] || '') + '</td><td class="pr-2 font-mono">' +
        esc((ai.scores || {})[k]) + '</td><td class="text-[#5D6575] font-mono">' + esc(JSON.stringify((ai.evidence || {})[k] || {})) + '</td></tr>').join('');
      const tel = d.telemetry || {};
      const telKeys = ['typed_chars','pasted_chars','paste_events','student_self_edit_ratio','ai_prompt_copy_paste_similarity','active_time_s','time_on_task_s','idle_gaps','student_stuck_attempts','scaffolding_tier'];
      const telHtml = telKeys.map(k => '<span class="mr-3">' + esc(k) + '=<b>' + esc(tel[k]) + '</b></span>').join('');
      const alerts = (d.rule_alerts || []).map(a => '<div><b>' + esc(a.rule_id) + '</b> [' + esc(a.severity) + '/' + esc(a.intervention) + '] ' + esc(a.message) + '</div>').join('') || '<i>Không có</i>';
      const traces = (d.tracing_logs || []).map(t => '<div>' + esc(t.created_at) + ': ' + (t.passed ? 'ĐẠT' : 'chưa đạt') + ' (' + esc(t.score_percent) + '%)</div>').join('') || '<i>Không có</i>';
      const llm = (d.llm_log || []).map(l => '<div class="border-t border-[#E4E7EC] py-1"><span class="text-[#5D6575]">' + esc(l.created_at) + ' ' + esc(l.agent_role) +
        (l.blocked ? ' [bị chặn: ' + esc(l.block_reason) + ']' : '') + (l.fallback ? ' [mẫu]' : '') + '</span><pre class="whitespace-pre-wrap">' + esc(l.response) + '</pre></div>').join('') || '<i>Không có</i>';
      const reviews = (d.reviews || []).map(v => '<div>' + esc(v.created_at) + ' • ' + esc(v.rater_name || v.rater_id) + ' (' + esc(v.rater_role) + ') • ' + esc(v.decision) +
        ' • ' + esc(DOMAINS.map(k => v.scores[k]).join('/')) + ' • ' + esc(v.reason) + '</div>').join('') || '<i>Chưa có</i>';
      document.getElementById('dBody').innerHTML =
        section('Nhóm / vòng', esc(groupLabel(d.study_group)) + ' / ' + esc(d.experiment_round) + ' • trạng thái: ' + esc(d.status)) +
        section('Mô hình Người học 6 chiều', lmHtml) +
        section('Mã giả & Diễn giải Sư phạm (D2)', d.pedagogical_explanation ? '<pre class="whitespace-pre-wrap text-xs bg-white p-2.5 rounded-lg border border-[#E4E7EC]">' + esc(d.pedagogical_explanation) + '</pre>' : '<i class="text-[#5D6575]">Sinh viên chưa nhập diễn giải</i>') +
        section('Mã nguồn', '<pre class="whitespace-pre-wrap font-mono text-[11px] bg-white p-2.5 rounded-lg border border-[#E4E7EC] max-h-72 overflow-auto">' + esc(d.code_snippet) + '</pre>') +
        section('Kết quả test chuẩn', tests) + section('Test biên của sinh viên', edges) +
        section('Rubric AI (' + (ai.scoring_method || '') + ', ' + (ai.tier || '') + ')', '<table>' + rub + '</table>') +
        section('Telemetry (máy chủ)', telHtml) + section('Cảnh báo quy tắc', alerts) + section('Code Tracing', traces) +
        section('Nhật ký trợ lý AI', '<div class="max-h-60 overflow-auto">' + llm + '</div>') + section('Các thẩm định đã có', reviews);
      const box = document.getElementById('rScores');
      box.innerHTML = DOMAINS.map(k => '<label class="flex flex-col font-semibold">' + esc(k) + '<input type="number" min="1" max="4" step="0.1" id="rs_' + k +
        '" value="' + esc((ai.scores || {})[k] ?? '') + '" class="bg-[#F5F6F8] border border-[#E4E7EC] rounded-lg px-2 py-1 mt-1"></label>').join('');
      document.getElementById('rReason').value = ''; document.getElementById('rMsg').textContent = '';
      if (document.getElementById('adaptReason')) document.getElementById('adaptReason').value = '';
      if (document.getElementById('adaptMsg')) document.getElementById('adaptMsg').textContent = '';
      document.getElementById('detailModal').classList.remove('hidden');
    }
    function closeDetail(){ document.getElementById('detailModal').classList.add('hidden'); }
    async function assignAdaptiveForCurrentStudent(){
      if (!currentDetail) return;
      const reason = document.getElementById('adaptReason').value.trim();
      const action_type = document.getElementById('adaptActionType').value;
      const msg = document.getElementById('adaptMsg');
      if (!reason) { msg.textContent = 'Nhập lý do / hướng dẫn'; return; }
      const r = await api('/api/teacher/adapt-assign', {method:'POST', body:{student_id: currentDetail.student_id, task_id: currentDetail.task_id, action_type, reason}});
      const d = await r.json();
      msg.textContent = r.ok ? '✓ Đã giao nhiệm vụ thích ứng cho sinh viên.' : ('Lỗi: ' + (d.detail || 'không hợp lệ'));
      if (r.ok) document.getElementById('adaptReason').value = '';
    }

    async function submitReview(){
      if (!currentDetail) return;
      const scores = {};
      DOMAINS.forEach(k => { const v = document.getElementById('rs_' + k).value; scores[k] = v === '' ? null : parseFloat(v); });
      const body = { rater_role: document.getElementById('rRole').value, decision: document.getElementById('rDecision').value, scores: scores, reason: document.getElementById('rReason').value };
      const r = await api('/api/teacher/submissions/' + encodeURIComponent(currentDetail.id) + '/reviews', {method: 'POST', body: body});
      const d = await r.json();
      document.getElementById('rMsg').textContent = r.ok ? '✓ Đã lưu thẩm định.' : (typeof d.detail === 'string' ? d.detail : 'Dữ liệu không hợp lệ');
      if (r.ok) { loadQueue(); loadAgreement(); openDetail(currentDetail.id); }
    }

    let teacherTasksCache = [], teacherFormTests = [];
    function renderTeacherTestCases(){
      const box = document.getElementById('teacherTestCasesList');
      const rawEl = document.getElementById('ntTests');
      if (rawEl) rawEl.value = JSON.stringify(teacherFormTests, null, 2);
      if (!box) return;
      box.innerHTML = teacherFormTests.map((tc, i) => `
        <div class="bg-white border border-[#E4E7EC] rounded-lg px-2.5 py-1.5 flex items-center justify-between gap-2 text-[11px]">
          <div class="truncate"><b>#${i+1}</b> ${tc.hidden ? '<span class="px-1.5 py-0.5 rounded bg-[#FDF4E7] text-[#9A5A06] font-semibold">Ẩn</span> ' : ''}${tc.is_complexity_test ? '<span class="px-1.5 py-0.5 rounded bg-[#F1F3F7] text-[#1F2537] font-semibold">Hiệu năng</span> ' : ''}<code class="font-mono">${esc(JSON.stringify(tc.input_args))}</code> ➔ <code class="font-mono font-bold">${esc(JSON.stringify(tc.expected_output))}</code> <span class="text-[#5D6575]">${esc(tc.edge_description || '')}</span></div>
          <button type="button" onclick="removeTeacherTestCase(${i})" class="text-[#D0372D] hover:underline shrink-0">Xóa</button>
        </div>
      `).join('') || '<div class="text-[11px] text-[#5D6575] italic">Chưa có test case nào.</div>';
    }
    function addTeacherTestCase(){
      const rawIn = document.getElementById('tcBuilderIn').value;
      const expRaw = document.getElementById('tcBuilderExp').value.trim();
      const desc = document.getElementById('tcBuilderDesc').value.trim();
      const hidden = document.getElementById('tcBuilderHidden').checked;
      const isComp = document.getElementById('tcBuilderComplexity').checked;
      const mode = document.getElementById('ntIoMode').value;
      const inf = (document.getElementById('ntIn').value || '').toLowerCase();
      if (!rawIn.trim() && !rawIn.includes('\\n')) { alert('Nhập dữ liệu đầu vào'); return; }
      if (!expRaw) { alert('Nhập kết quả mong đợi'); return; }
      let input_args;
      try {
        if (mode === 'stdio') {
          input_args = {stdin: rawIn.replace(/\\r/g, '')};
        } else if (rawIn.trim().startsWith('{')) {
          input_args = JSON.parse(rawIn.trim());
        } else {
          const lines = rawIn.replace(/\\r/g, '').split('\\n');
          const parseArr = s => { const c = (s||'').trim().replace(/^\\[|\\]$/g,'').trim(); return (!c || c==='empty') ? [] : c.split(/[\\s,]+/).filter(Boolean).map(Number); };
          if (!inf.includes('list') && inf.includes('int')) input_args = {n: parseInt(lines[0].trim(), 10)};
          else if (inf.includes('list') && !inf.includes(',')) input_args = {nums: parseArr(lines[0])};
          else {
            const key2 = inf.includes('k:') ? 'k' : 'target';
            input_args = {nums: parseArr(lines[0])};
            input_args[key2] = parseInt((lines[1] || '0').trim(), 10);
          }
        }
      } catch(e) { alert('Đầu vào không hợp lệ: ' + e); return; }
      let expected_output;
      if (mode === 'stdio') expected_output = expRaw;
      else { try { expected_output = JSON.parse(expRaw); } catch(e) { expected_output = expRaw; } }
      const item = {input_args, expected_output, hidden, edge_description: desc || (hidden ? 'Test ẩn' : 'Test mẫu')};
      if (isComp) { item.is_complexity_test = true; item.time_budget_ms = 40.0; }
      teacherFormTests.push(item);
      document.getElementById('tcBuilderIn').value = '';
      document.getElementById('tcBuilderExp').value = '';
      document.getElementById('tcBuilderDesc').value = '';
      document.getElementById('tcBuilderHidden').checked = false;
      document.getElementById('tcBuilderComplexity').checked = false;
      renderTeacherTestCases();
    }
    function removeTeacherTestCase(i){ teacherFormTests.splice(i, 1); renderTeacherTestCases(); }
    async function loadTeacherTasks(){
      const r = await api('/api/teacher/tasks');
      if (!r.ok) return;
      teacherTasksCache = await r.json();
      const tb = document.getElementById('teacherTasksBody');
      if (!tb) return;
      tb.innerHTML = teacherTasksCache.map((t, idx) => {
        const tests = t.standard_test_cases || [];
        const pubN = tests.filter(x => !x.hidden).length;
        const hidN = tests.length - pubN;
        const modeBadge = t.io_mode === 'stdio' ? 'bg-[#FBF4EE] text-[#B4703E]' : 'bg-[#F1F3F7] text-[#1F2537]';
        return `<tr class="border-b border-[#EFF1F4]">
          <td class="py-2 pr-3"><div class="font-bold text-[#171B26]">${esc(t.title)}</div><div class="text-[10.5px] font-mono text-[#5D6575]">${esc(t.id)} • ${esc(t.function_name)}()</div></td>
          <td class="py-2 pr-3"><div>${esc(t.category)}</div><div class="text-[10.5px] text-[#9A5A06] font-semibold">${esc(t.difficulty)}</div></td>
          <td class="py-2 pr-3"><span class="px-2 py-0.5 rounded-full text-[10.5px] font-bold ${modeBadge}">${t.io_mode === 'stdio' ? 'STDIN/STDOUT' : 'Function'}</span></td>
          <td class="py-2 pr-3 font-mono">${pubN} / ${hidN}</td>
          <td class="py-2 text-right whitespace-nowrap space-x-1">
            <button onclick="editTeacherTask(${idx})" class="btn-soft px-2.5 py-1 text-[11px]">Sửa</button>
            <button onclick="deleteTeacherTask('${esc(t.id)}')" class="px-2.5 py-1 rounded-lg text-[11px] font-semibold text-[#D0372D] bg-[#FDEDEC] border border-[#F8CECB]">Xóa</button>
          </td>
        </tr>`;
      }).join('') || '<tr><td colspan="5" class="py-3 text-center text-[#5D6575]">Chưa có bài toán nào.</td></tr>';
    }
    function editTeacherTask(idx){
      const t = teacherTasksCache[idx];
      if (!t) return;
      document.getElementById('ntEditId').value = t.id;
      document.getElementById('ntTitle').value = t.title || '';
      document.getElementById('ntCat').value = t.category || '';
      document.getElementById('ntDiff').value = t.difficulty || 'Medium';
      document.getElementById('ntFn').value = t.function_name || '';
      document.getElementById('ntIoMode').value = t.io_mode || 'function';
      document.getElementById('ntIn').value = t.input_format || '';
      document.getElementById('ntOut').value = t.output_format || '';
      document.getElementById('ntDesc').value = t.description || '';
      document.getElementById('ntConstraints').value = t.constraints || '';
      document.getElementById('ntBoiler').value = t.boilerplate_code || '';
      document.getElementById('ntRef').value = t.reference_solution || '';
      teacherFormTests = Array.isArray(t.standard_test_cases) ? JSON.parse(JSON.stringify(t.standard_test_cases)) : [];
      renderTeacherTestCases();
      document.getElementById('ntFormHeading').innerHTML = '<i class="fa-solid fa-pen-to-square text-[#B4703E]"></i> Chỉnh sửa Bài toán: ' + esc(t.id);
      document.getElementById('ntSubmitBtn').textContent = 'Lưu thay đổi';
      document.getElementById('ntCancelEditBtn').classList.remove('hidden');
      document.getElementById('ntMsg').textContent = '';
      document.getElementById('taskFormCard').scrollIntoView({behavior: 'smooth'});
    }
    function resetTaskForm(){
      ['ntEditId','ntTitle','ntCat','ntFn','ntIn','ntOut','ntDesc','ntConstraints','ntBoiler','ntRef','ntTests'].forEach(id => { const el = document.getElementById(id); if (el) el.value = ''; });
      document.getElementById('ntDiff').value = 'Medium';
      document.getElementById('ntIoMode').value = 'function';
      teacherFormTests = []; renderTeacherTestCases();
      document.getElementById('ntFormHeading').innerHTML = '<i class="fa-solid fa-code-branch text-[#B4703E]"></i> Thêm Bài toán Mới';
      document.getElementById('ntSubmitBtn').textContent = 'Thêm bài toán';
      document.getElementById('ntCancelEditBtn').classList.add('hidden');
    }
    async function saveTeacherTask(){
      const msg = document.getElementById('ntMsg');
      let tests = [];
      try { tests = JSON.parse(document.getElementById('ntTests').value || '[]'); }
      catch(e) { msg.textContent = 'JSON test chuẩn không hợp lệ'; return; }
      const editId = document.getElementById('ntEditId').value.trim();
      const body = {
        title: document.getElementById('ntTitle').value.trim(),
        category: document.getElementById('ntCat').value.trim() || 'Thuật toán',
        difficulty: document.getElementById('ntDiff').value,
        io_mode: document.getElementById('ntIoMode') ? document.getElementById('ntIoMode').value : 'function',
        function_name: document.getElementById('ntFn').value.trim(),
        input_format: document.getElementById('ntIn').value.trim() || 'nums: List[int]',
        output_format: document.getElementById('ntOut').value.trim() || 'int',
        constraints: document.getElementById('ntConstraints') ? document.getElementById('ntConstraints').value.trim() : '',
        description: document.getElementById('ntDesc').value.trim(),
        boilerplate_code: document.getElementById('ntBoiler').value,
        reference_solution: document.getElementById('ntRef').value,
        standard_test_cases: tests,
      };
      const url = editId ? ('/api/teacher/tasks/' + encodeURIComponent(editId)) : '/api/teacher/tasks';
      const r = await api(url, {method: editId ? 'PUT' : 'POST', body});
      const d = await r.json();
      msg.textContent = r.ok ? (editId ? '✓ Đã cập nhật bài toán.' : ('✓ Đã thêm bài toán: ' + d.id)) : ('Lỗi: ' + (typeof d.detail === 'string' ? d.detail : 'kiểm tra lại dữ liệu'));
      if (r.ok) { resetTaskForm(); loadTeacherTasks(); }
    }
    async function deleteTeacherTask(tid){
      if (!confirm('Xóa bài toán ' + tid + '?')) return;
      const r = await api('/api/teacher/tasks/' + encodeURIComponent(tid), {method: 'DELETE'});
      const d = await r.json();
      if (!r.ok) { alert(typeof d.detail === 'string' ? d.detail : 'Không thể xóa bài toán'); return; }
      loadTeacherTasks();
    }

    async function loadStudyCourses(){
      const r = await api('/api/study/courses');
      if (!r.ok) return;
      const courses = await r.json();
      const sel = document.getElementById('studyCourseSelect');
      const prev = sel.value;
      sel.innerHTML = courses.length
        ? courses.map(c => `<option value="${esc(c.id)}">${esc(c.code)} – ${esc(c.name)}${c.term ? ' (' + esc(c.term) + ')' : ''}</option>`).join('')
        : '<option value="">(Chưa có học phần)</option>';
      if (prev && courses.some(c => String(c.id) === String(prev))) sel.value = prev;
      if (courses.length) loadStudyEnrollments();
      else document.getElementById('studyEnrollmentsBox').innerHTML = '<i class="text-[#5D6575]">Hãy tạo học phần trước khi phân nhóm.</i>';
    }
    async function createStudyCourse(){
      const code = document.getElementById('courseCode').value.trim();
      const name = document.getElementById('courseName').value.trim();
      const term = document.getElementById('courseTerm').value.trim() || null;
      const msg = document.getElementById('courseMsg');
      if (!code || !name) { msg.textContent = 'Nhập đủ mã và tên HP'; return; }
      const r = await api('/api/study/courses', {method:'POST', body:{code, name, term}});
      const d = await r.json();
      msg.textContent = r.ok ? '✓ Đã tạo học phần.' : ('Lỗi: ' + (d.detail || 'không hợp lệ'));
      if (r.ok) { document.getElementById('courseCode').value=''; document.getElementById('courseName').value=''; await loadStudyCourses(); document.getElementById('studyCourseSelect').value = String(d.id); loadStudyEnrollments(); }
    }
    async function loadStudyEnrollments(){
      const cid = document.getElementById('studyCourseSelect').value;
      const box = document.getElementById('studyEnrollmentsBox');
      if (!cid) { box.innerHTML = ''; return; }
      const r = await api('/api/study/enrollments?course_id=' + encodeURIComponent(cid));
      if (!r.ok) return;
      const list = await r.json();
      if (!list.length) { box.innerHTML = '<i class="text-[#5D6575]">Chưa có sinh viên nào được phân nhóm trong học phần này.</i>'; return; }
      const tn = list.filter(x => x.study_group === 'EXPERIMENTAL').length;
      const dc = list.filter(x => x.study_group === 'CONTROL').length;
      box.innerHTML = `<div class="mb-2 text-[#353B48]">Tổng: <b>${list.length}</b> SV • Thực nghiệm (TN): <b class="text-[#1E7B52]">${tn}</b> • Đối chứng (ĐC): <b class="text-[#9A5A06]">${dc}</b></div>` +
        '<table class="w-full text-left border-collapse"><thead><tr class="text-[#5D6575] border-b border-[#E4E7EC]"><th class="py-1.5 pr-3">Mã SV</th><th class="py-1.5 pr-3">Nhóm</th><th class="py-1.5 pr-3">Vòng</th><th class="py-1.5">Thao tác</th></tr></thead><tbody>' +
        list.map(e => {
          const nextG = e.study_group === 'EXPERIMENTAL' ? 'CONTROL' : 'EXPERIMENTAL';
          const badge = e.study_group === 'EXPERIMENTAL' ? 'bg-[#E6F4EC] text-[#1E7B52]' : 'bg-[#FDF4E7] text-[#9A5A06]';
          return `<tr class="border-b border-[#EFF1F4]"><td class="py-1.5 pr-3 font-mono font-semibold">${esc(e.user_id)}</td><td class="py-1.5 pr-3"><span class="px-2 py-0.5 rounded-full text-[11px] font-bold ${badge}">${esc(groupLabel(e.study_group))}</span></td><td class="py-1.5 pr-3">Vòng ${esc(e.experiment_round)}</td><td class="py-1.5"><button onclick="moveStudyGroup(${esc(e.course_id)}, '${esc(e.user_id)}', '${nextG}', ${esc(e.experiment_round)})" class="btn-soft px-2 py-0.5 text-[11px]">Đổi sang ${groupLabel(nextG)}</button></td></tr>`;
        }).join('') + '</tbody></table>';
    }
    async function autoAssignGroups(){
      const cid = parseInt(document.getElementById('studyCourseSelect').value, 10);
      const rnd = parseInt(document.getElementById('studyRound').value || '1', 10);
      const raw = document.getElementById('studyUserIds').value || '';
      const ids = raw.split(/[\\s,;]+/).map(s => s.trim()).filter(Boolean);
      const msg = document.getElementById('assignMsg');
      if (!cid || !ids.length) { msg.textContent = 'Chọn HP và nhập mã SV'; return; }
      const r = await api('/api/study/enrollments/auto-assign', {method:'POST', body:{course_id: cid, user_ids: ids, experiment_round: rnd}});
      const d = await r.json();
      msg.textContent = r.ok ? `✓ Đã phân ${d.assigned} SV (tổng TN/ĐC cân bằng).` : ('Lỗi: ' + (d.detail || 'không hợp lệ'));
      if (r.ok) { document.getElementById('studyUserIds').value=''; loadStudyEnrollments(); }
    }
    async function moveStudyGroup(cid, uid, group, rnd){
      const r = await api('/api/study/enrollments', {method:'POST', body:{course_id: cid, user_id: uid, study_group: group, experiment_round: rnd}});
      if (r.ok) loadStudyEnrollments();
    }

    async function loadAgreement(){
      const d = await (await api('/api/teacher/reviews/agreement')).json();
      let html = '<p class="mb-2">Số bài có cả 2 người chấm: <b>' + esc(d.submissions_with_both_reviews) + '</b>. ' + esc(d.method) + '</p><table class="text-left"><tr class="text-[#5D6575]"><th class="pr-4">Miền</th><th class="pr-4">n</th><th class="pr-4">% đồng thuận</th><th>Kappa (QW)</th></tr>';
      DOMAINS.forEach(k => { const x = d.domains[k]; html += '<tr><td class="pr-4 font-bold">' + esc(k) + '</td><td class="pr-4">' + esc(x.n) + '</td><td class="pr-4">' + esc(x.percent_agreement ?? '—') + '</td><td>' + esc(x.quadratic_weighted_kappa ?? '—') + '</td></tr>'; });
      document.getElementById('agreementBox').innerHTML = html + '</table>';
    }
    async function createStudent(){
      const r = await api('/api/admin/students', {method:'POST', body:{username: document.getElementById('newUser').value.trim(), full_name: document.getElementById('newName').value.trim()}});
      const d = await r.json();
      document.getElementById('accountResult').textContent = r.ok ? (d.username + ',' + d.temp_password) : ('Lỗi: ' + (typeof d.detail === 'string' ? d.detail : 'dữ liệu không hợp lệ'));
    }
    async function importStudents(){
      const r = await api('/api/admin/students/import', {method:'POST', body:{csv_text: document.getElementById('csvImport').value}});
      const d = await r.json();
      if (!r.ok) { document.getElementById('accountResult').textContent = 'Lỗi nhập CSV'; return; }
      document.getElementById('accountResult').textContent = 'username,temp_password\\n' + d.accounts.map(a => a.username + ',' + (a.created ? a.temp_password : '(đã tồn tại)')).join('\\n') +
        (d.errors.length ? '\\nLỗi: ' + d.errors.map(e => 'dòng ' + e.line).join(', ') : '');
    }
    init();
  </script>
</body>
</html>
"""
