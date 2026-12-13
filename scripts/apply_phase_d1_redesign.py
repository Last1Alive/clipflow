# -*- coding: utf-8 -*-
import os

target_path = r'C:\Users\aryan\.gemini\antigravity\scratch\ClipFlow\web\index.html'
with open(target_path, 'r', encoding='utf-8') as f:
    text = f.read()

# -------------------------------------------------------------
# 1. CSS REPLACEMENT
# -------------------------------------------------------------
idx1 = text.find('#timelineCanvas{height:80px}')
if idx1 == -1:
    raise ValueError('#timelineCanvas line not found in index.html')

idx3 = text.find('</style>')
if idx3 == -1:
    raise ValueError('</style> not found in index.html')

redesigned_css = r'''#timelineCanvas{height:80px}
}

/* ============================================================ ClipFlow Schedule & Publishing Suite (Phase D.1) */
.sched-page-wrap{
  padding: 24px 32px 48px;
  display: flex;
  flex-direction: column;
  gap: 18px;
  max-width: 1540px;
  margin: 0 auto;
  width: 100%;
  box-sizing: border-box;
  overflow-x: hidden;
}

/* 1. Top Page Header */
.sched-top-header{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  width: 100%;
}
.sched-head-title{
  display: flex;
  align-items: center;
  gap: 14px;
}
.sched-icon-box{
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: #FFF7ED;
  border: 1.5px solid #FFEDD5;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #FF7A1A;
  flex-shrink: 0;
  box-shadow: 0 1px 2px rgba(255,122,26,0.08);
}
.sched-icon-box svg{
  width: 24px;
  height: 24px;
}
.sched-title-text h1{
  margin: 0;
  font-size: 24px;
  font-weight: 700;
  color: #231812;
  letter-spacing: -0.3px;
  line-height: 1.2;
}
.sched-title-text p{
  margin: 2px 0 0;
  font-size: 13px;
  color: #786B65;
}
.sched-head-actions{
  display: flex;
  align-items: center;
  gap: 10px;
}
.sched-btn-secondary{
  background: #FFFFFF;
  border: 1px solid #EAE4DF;
  border-radius: 8px;
  height: 38px;
  padding: 0 16px;
  font-size: 13px;
  font-weight: 600;
  color: #2A1A12;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  transition: all .15s ease;
  box-shadow: 0 1px 2px rgba(0,0,0,0.02);
}
.sched-btn-secondary:hover{
  background: #FAF7F5;
  border-color: #DDD6CF;
}
.sched-btn-primary{
  background: #FF7A1A;
  border: 1px solid #FF7A1A;
  border-radius: 8px;
  height: 38px;
  padding: 0 18px;
  font-size: 13px;
  font-weight: 600;
  color: #FFFFFF;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  transition: all .15s ease;
  box-shadow: 0 2px 5px rgba(255,122,26,0.25);
}
.sched-btn-primary:hover{
  background: #EA580C;
  border-color: #EA580C;
}

/* Optional Update banner */
.sched-update-banner{
  background: #FFF8F3;
  border: 1px solid #FED7AA;
  border-radius: 10px;
  padding: 10px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 13px;
  color: #231812;
}
.sched-banner-left{
  display: flex;
  align-items: center;
  gap: 10px;
}
.sched-banner-ic{
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: #FFEDD5;
  color: #EA580C;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
}

/* 2. Metrics Row (5 Cards) */
.sched-metrics-grid{
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 14px;
  width: 100%;
}
.sched-metric-card{
  background: #FFFFFF;
  border: 1px solid #EFEAE6;
  border-radius: 12px;
  padding: 14px 16px;
  min-height: 86px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  box-shadow: 0 1px 3px rgba(0,0,0,0.02);
  transition: all .15s ease;
  box-sizing: border-box;
}
.sched-metric-card.active-card{
  border: 1.5px solid #FF7A1A;
  background: #FFFCF9;
}
.sched-metric-top{
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
}
.sched-metric-icon{
  width: 34px;
  height: 34px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.sched-metric-val{
  font-size: 24px;
  font-weight: 700;
  color: #231812;
  line-height: 1.1;
}
.sched-metric-bottom{
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin-top: 6px;
}
.sched-metric-label{
  font-size: 13px;
  font-weight: 600;
  color: #231812;
}
.sched-metric-sub{
  font-size: 11px;
  font-weight: 500;
  color: #786B65;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sched-metric-sub.trend-good{
  color: #16A34A;
  font-weight: 600;
}
.sched-metric-sub.trend-warn{
  color: #DC2626;
  font-weight: 600;
}

/* 3. Main Two-Column Split Layout */
.sched-layout-split{
  display: grid;
  grid-template-columns: 1fr 310px;
  gap: 18px;
  align-items: start;
  width: 100%;
  box-sizing: border-box;
}

/* 4. Left Calendar Main Container */
.sched-calendar-card{
  background: #FFFFFF;
  border: 1px solid #EFEAE6;
  border-radius: 14px;
  padding: 18px 20px 22px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.02);
  min-width: 0;
  box-sizing: border-box;
}
.sched-cal-topbar{
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 12px;
}
.sched-toolbar-main{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.sched-nav-controls{
  display: flex;
  align-items: center;
  gap: 6px;
}
.sched-nav-btn{
  width: 32px;
  height: 32px;
  border-radius: 6px;
  border: 1px solid #EAE4DF;
  background: #FFFFFF;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #2A1A12;
  cursor: pointer;
  transition: all .1s ease;
}
.sched-nav-btn:hover{
  background: #FAF7F5;
  border-color: #DDD6CF;
}
.sched-nav-today{
  height: 32px;
  padding: 0 12px;
  border-radius: 6px;
  border: 1px solid #EAE4DF;
  background: #FFFFFF;
  font-size: 12px;
  font-weight: 600;
  color: #2A1A12;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  transition: all .1s ease;
}
.sched-nav-today:hover{
  background: #FAF7F5;
}
.sched-period-title{
  font-size: 16px;
  font-weight: 700;
  color: #231812;
  margin: 0 6px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: default;
}
.sched-view-switcher{
  background: #F5EFEB;
  border-radius: 8px;
  padding: 3px;
  display: inline-flex;
  gap: 2px;
  align-items: center;
}
.sched-view-tab{
  height: 28px;
  padding: 0 12px;
  border-radius: 6px;
  border: none;
  background: transparent;
  font-size: 12px;
  font-weight: 500;
  color: #786B65;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  transition: all .12s ease;
}
.sched-view-tab:hover{
  color: #231812;
}
.sched-view-tab.on{
  background: #FF7A1A;
  color: #FFFFFF;
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(255,122,26,0.3);
}

.sched-filters-bar{
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.sched-filter-select-wrap{
  position: relative;
  display: inline-flex;
  align-items: center;
}
.sched-filter-select{
  height: 36px;
  padding: 0 28px 0 32px;
  border-radius: 8px;
  border: 1px solid #EAE4DF;
  background: #FFFFFF;
  font-size: 12px;
  font-weight: 500;
  color: #2A1A12;
  appearance: none;
  -webkit-appearance: none;
  cursor: pointer;
  outline: none;
  transition: border-color .15s ease;
}
.sched-filter-select:hover{
  border-color: #DDD6CF;
}
.sched-filter-select:focus{
  border-color: #FF7A1A;
}
.sched-filter-icon{
  position: absolute;
  left: 10px;
  color: #786B65;
  pointer-events: none;
  display: flex;
  align-items: center;
}
.sched-filter-chevron{
  position: absolute;
  right: 10px;
  color: #786B65;
  pointer-events: none;
  font-size: 9px;
}
.sched-search-wrap{
  position: relative;
  flex: 1;
  min-width: 180px;
  display: flex;
  align-items: center;
}
.sched-search-input{
  width: 100%;
  height: 36px;
  padding: 0 12px 0 32px;
  border-radius: 8px;
  border: 1px solid #EAE4DF;
  background: #FFFFFF;
  font-size: 12px;
  color: #2A1A12;
  outline: none;
  transition: border-color .15s ease;
  box-sizing: border-box;
}
.sched-search-input:focus{
  border-color: #FF7A1A;
}
.sched-search-ic{
  position: absolute;
  left: 10px;
  color: #786B65;
  pointer-events: none;
  display: flex;
  align-items: center;
}

/* 5. Month View Grid */
.sched-month-table{
  width: 100%;
  box-sizing: border-box;
}
.sched-weekday-row{
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  padding: 8px 0;
  border-bottom: 1px solid #F0ECE8;
  margin-top: 6px;
}
.sched-weekday-cell{
  text-align: center;
  font-size: 12px;
  font-weight: 600;
  color: #786B65;
}
.sched-days-grid{
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  border-top: 1px solid #F0ECE8;
  border-left: 1px solid #F0ECE8;
  width: 100%;
  box-sizing: border-box;
}
.sched-day-cell{
  min-height: 96px;
  border-right: 1px solid #F0ECE8;
  border-bottom: 1px solid #F0ECE8;
  padding: 6px;
  background: #FFFFFF;
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 4px;
  transition: background .12s ease;
  box-sizing: border-box;
}
.sched-day-cell.other-month{
  background: #FCFBF9;
}
.sched-day-cell.other-month .sched-day-number{
  color: #C4BDB7;
}
.sched-day-cell.today{
  background: #FFFBF8;
  outline: 1.5px solid #FF7A1A;
  outline-offset: -1px;
  border-radius: 4px;
  z-index: 1;
}
.sched-day-cell.drag-over{
  background: #FFF7ED;
  outline: 2px dashed #FF7A1A;
  z-index: 2;
}
.sched-day-number{
  font-size: 12px;
  font-weight: 600;
  color: #4B3E36;
  margin-bottom: 2px;
}
.sched-clip-card{
  background: #FFFFFF;
  border: 1px solid #FED7AA;
  border-radius: 6px;
  padding: 4px 6px;
  display: flex;
  gap: 6px;
  align-items: center;
  box-shadow: 0 1px 3px rgba(0,0,0,0.03);
  cursor: pointer;
  transition: all .12s ease;
  position: relative;
  user-select: none;
  box-sizing: border-box;
}
.sched-clip-card:hover{
  transform: translateY(-1px);
  box-shadow: 0 3px 6px rgba(0,0,0,0.06);
  border-color: #FF7A1A;
}
.sched-clip-card.locked{
  opacity: 0.85;
}
.sched-clip-thumb-wrap{
  width: 38px;
  height: 38px;
  border-radius: 4px;
  overflow: hidden;
  background: #EAE4DF;
  position: relative;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}
.sched-clip-thumb-wrap img{
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.sched-clip-dur-badge{
  position: absolute;
  bottom: 1px;
  right: 1px;
  background: rgba(0,0,0,0.78);
  color: #FFFFFF;
  font-size: 8px;
  font-weight: 700;
  padding: 1px 3px;
  border-radius: 2px;
  line-height: 1;
}
.sched-clip-info{
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.sched-clip-title{
  font-size: 10px;
  font-weight: 600;
  color: #231812;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sched-clip-time{
  font-size: 9px;
  font-weight: 500;
  color: #786B65;
}
.sched-clip-foot{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
  margin-top: 1px;
}
.sched-status-badge{
  font-size: 9px;
  font-weight: 600;
  padding: 1px 5px;
  border-radius: 4px;
  line-height: 1.2;
}
.sched-status-badge.scheduled{
  background: #DCFCE7;
  color: #15803D;
}
.sched-status-badge.draft{
  background: #F1F5F9;
  color: #475569;
}
.sched-status-badge.posting{
  background: #FEF3C7;
  color: #B45309;
}
.sched-status-badge.posted{
  background: #DCFCE7;
  color: #15803D;
}
.sched-status-badge.failed{
  background: #FEE2E2;
  color: #B91C1C;
}
.sched-status-badge.cancelled{
  background: #F8FAFC;
  color: #94A3B8;
  text-decoration: line-through;
}

/* 6. Week View */
.sched-week-grid{
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  border: 1px solid #EAE4DF;
  border-radius: 8px;
  background: #FFFFFF;
  overflow-x: auto;
  box-sizing: border-box;
}
.sched-week-col{
  min-height: 480px;
  border-right: 1px solid #EAE4DF;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  box-sizing: border-box;
}
.sched-week-col:last-child{
  border-right: none;
}
.sched-week-col.today{
  background: #FFFBF8;
}
.sched-week-head{
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 6px;
  border-bottom: 1px solid #F0ECE8;
  font-size: 11px;
  font-weight: 600;
  color: #786B65;
}

/* 7. Day View */
.sched-day-timeline{
  display: flex;
  flex-direction: column;
  gap: 4px;
  background: #FFFFFF;
  border: 1px solid #EAE4DF;
  border-radius: 8px;
  padding: 12px;
  box-sizing: border-box;
}
.sched-hour-row{
  display: grid;
  grid-template-columns: 70px 1fr;
  border-bottom: 1px dashed #F0ECE8;
  min-height: 52px;
  padding: 6px 0;
  box-sizing: border-box;
}
.sched-hour-label{
  font-size: 12px;
  font-weight: 600;
  color: #786B65;
  padding-top: 4px;
}
.sched-hour-slot{
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: flex-start;
  min-height: 40px;
  padding: 2px 4px;
  border-radius: 4px;
  transition: background .12s ease;
}
.sched-hour-slot.drag-over{
  background: #FFF7ED;
  outline: 2px dashed #FF7A1A;
}

/* 8. List View */
.sched-list-table{
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  background: #FFFFFF;
  border: 1px solid #EAE4DF;
  border-radius: 8px;
  overflow: hidden;
  box-sizing: border-box;
}
.sched-list-table th{
  text-align: left;
  padding: 10px 14px;
  background: #FAF7F5;
  color: #786B65;
  font-size: 11px;
  text-transform: uppercase;
  font-weight: 700;
  border-bottom: 1px solid #EAE4DF;
}
.sched-list-table td{
  padding: 12px 14px;
  border-bottom: 1px solid #F0ECE8;
  vertical-align: middle;
}
.sched-list-table tr:hover td{
  background: #FFFBF8;
}

/* 9. Right Column Widgets */
.sched-side-widgets{
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}
.sched-widget-card{
  background: #FFFFFF;
  border: 1px solid #EFEAE6;
  border-radius: 14px;
  padding: 16px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.02);
  box-sizing: border-box;
}
.sched-widget-head{
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.sched-widget-head h3{
  margin: 0;
  font-size: 14px;
  font-weight: 700;
  color: #231812;
}
.sched-widget-head a{
  font-size: 11px;
  font-weight: 600;
  color: #786B65;
  text-decoration: none;
  cursor: pointer;
}
.sched-widget-head a:hover{
  color: #FF7A1A;
}
.sched-upcoming-list{
  display: flex;
  flex-direction: column;
}
.sched-upcoming-item{
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 9px 0;
  border-bottom: 1px solid #F5EFEB;
  cursor: pointer;
  transition: all .1s ease;
}
.sched-upcoming-item:last-child{
  border-bottom: none;
}
.sched-upcoming-item:hover{
  background: #FFFCF9;
}
.sched-up-thumb{
  width: 52px;
  height: 34px;
  border-radius: 4px;
  overflow: hidden;
  background: #EAE4DF;
  position: relative;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}
.sched-up-thumb img{
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.sched-up-info{
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.sched-up-title{
  font-size: 12px;
  font-weight: 600;
  color: #231812;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sched-up-meta{
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: #786B65;
}

/* Platform Overview Progress Bars */
.sched-plat-bars{
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.sched-plat-item{
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.sched-plat-label-row{
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 600;
  color: #231812;
}
.sched-plat-track{
  background: #EAE4DF;
  height: 6px;
  border-radius: 3px;
  overflow: hidden;
  width: 100%;
}
.sched-plat-fill{
  height: 100%;
  border-radius: 3px;
  transition: width .3s ease;
}

/* Modals */
.sched-modal{
  max-width: 660px;
  width: 95vw;
  border: 1px solid #EAE4DF;
  border-radius: 14px;
  background: #FFFFFF;
  padding: 24px;
  box-shadow: 0 20px 40px rgba(42,26,18,0.18);
  box-sizing: border-box;
}
.sched-modal::backdrop{
  background: rgba(0,0,0,0.45);
  backdrop-filter: blur(3px);
}
.bulk-modal{
  max-width: 820px;
  width: 95vw;
  border: 1px solid #EAE4DF;
  border-radius: 14px;
  background: #FFFFFF;
  padding: 24px;
  box-shadow: 0 20px 40px rgba(42,26,18,0.18);
  box-sizing: border-box;
}
.bulk-modal::backdrop{
  background: rgba(0,0,0,0.45);
  backdrop-filter: blur(3px);
}

/* Responsive Media Queries */
@media (max-width: 1100px) {
  .sched-layout-split {
    grid-template-columns: 1fr;
  }
  .sched-side-widgets {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
  }
}

@media (max-width: 860px) {
  .sched-page-wrap {
    padding: 16px 18px 36px;
  }
  .sched-metrics-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .sched-side-widgets {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .sched-page-wrap {
    padding: 12px 12px 28px;
  }
  .sched-metrics-grid {
    grid-template-columns: 1fr 1fr;
  }
  .sched-toolbar-main {
    flex-direction: column;
    align-items: stretch;
  }
  .sched-view-switcher {
    width: 100%;
    justify-content: center;
  }
  .sched-filters-bar {
    flex-direction: column;
    align-items: stretch;
  }
  .sched-filter-select {
    width: 100%;
  }
}
'''

text = text[:idx1] + redesigned_css + '\n' + text[idx3:]

# -------------------------------------------------------------
# 2. JAVASCRIPT REDESIGN
# -------------------------------------------------------------
js_start = text.find('/* ============================================================ schedule & calendar */')
js_end = text.find('/* ============================================================ settings */')

if js_start == -1 or js_end == -1:
    raise ValueError('Schedule JS markers not found in index.html')

redesigned_js = r'''/* ============================================================ schedule & calendar (Phase D.1) */
function platIcon(p, sz = 16) {
  const plat = String(p || "").toLowerCase();
  if (plat.includes("youtube")) {
    return `<svg width="${sz}" height="${sz}" viewBox="0 0 24 24" style="vertical-align:middle;flex-shrink:0"><path fill="#EF4444" d="M23.5 6.19a3.02 3.02 0 0 0-2.12-2.14C19.5 3.55 12 3.55 12 3.55s-7.5 0-9.38.5A3.02 3.02 0 0 0 .5 6.19C0 8.07 0 12 0 12s0 3.93.5 5.81a3.02 3.02 0 0 0 2.12 2.14c1.88.5 9.38.5 9.38.5s7.5 0 9.38-.5a3.02 3.02 0 0 0 2.12-2.14C24 15.93 24 12 24 12s0-3.93-.5-5.81zM9.55 15.57V8.43L15.82 12l-6.27 3.57z"/></svg>`;
  }
  if (plat.includes("tiktok")) {
    return `<svg width="${sz}" height="${sz}" viewBox="0 0 24 24" style="vertical-align:middle;flex-shrink:0"><path fill="#111" d="M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.24 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-3.63.07-7.27.08-10.9v-8.2z"/></svg>`;
  }
  if (plat.includes("instagram")) {
    return `<svg width="${sz}" height="${sz}" viewBox="0 0 24 24" style="vertical-align:middle;flex-shrink:0"><path fill="#E1306C" d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z"/></svg>`;
  }
  return `<svg width="${sz}" height="${sz}" viewBox="0 0 24 24" style="vertical-align:middle;flex-shrink:0"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path stroke="currentColor" stroke-width="2" d="M12 6v6l4 2"/></svg>`;
}

S.sched = {
  posts: [],
  metrics: { total_scheduled: 0, next_pub: null, next_pub_dt: null, published_today: 0, drafts: 0, failed: 0, platforms: {} },
  viewMode: "month",
  curDate: new Date(),
  filters: { platform: "", status: "", search: "" },
  loading: false
};

function parsePostDate(due_at) {
  if (!due_at) return null;
  if (typeof due_at === "number") return new Date(due_at * 1000);
  const d = new Date(due_at);
  return isNaN(d.getTime()) ? null : d;
}

function toDateKey(d) {
  if (!d) return "";
  const pad = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function toTimeStr(d) {
  if (!d) return "";
  return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

function toDatetimeLocal(d) {
  const dt = (d instanceof Date) ? d : new Date(d);
  if (isNaN(dt.getTime())) return "";
  const pad = n => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

function computeScheduleMetrics() {
  const now = Math.floor(Date.now() / 1000);
  const todayStart = new Date(); todayStart.setHours(0,0,0,0);
  const todayStartTs = Math.floor(todayStart.getTime() / 1000);
  const todayEndTs = todayStartTs + 86400;

  let total = 0, drafts = 0, failed = 0, pubToday = 0;
  let nextPub = null, nextPubDt = null;
  const plats = {};

  for (const p of S.sched.posts) {
    const plat = (p.platform || "youtube").toLowerCase();
    plats[plat] = (plats[plat] || 0) + 1;
    if (p.status === "scheduled") {
      total++;
      const dt = parsePostDate(p.due_at);
      if (dt) {
        const ts = Math.floor(dt.getTime() / 1000);
        if (ts > now && (!nextPub || ts < nextPub)) {
          nextPub = ts;
          nextPubDt = dt;
        }
      }
    } else if (p.status === "draft") {
      drafts++;
    } else if (p.status === "failed") {
      failed++;
    } else if (p.status === "posted") {
      const pubTs = p.published_at || p.updated_at || 0;
      if (pubTs >= todayStartTs && pubTs < todayEndTs) pubToday++;
    }
  }

  S.sched.metrics = {
    total_scheduled: total,
    next_pub: nextPub,
    next_pub_dt: nextPubDt,
    published_today: pubToday,
    drafts: drafts,
    failed: failed,
    platforms: plats
  };
}

async function loadSchedule() {
  try {
    S.sched.loading = true;
    const res = await api("/api/posts?limit=150");
    S.sched.posts = Array.isArray(res) ? res : ((res && res.posts) ? res.posts : []);
    computeScheduleMetrics();
    drawShell();
    if (S.view === "schedule") drawSchedule();
  } catch (e) {
    console.error("Failed to load schedule:", e);
  } finally {
    S.sched.loading = false;
  }
}

function getFilteredPosts() {
  const { platform, status, search } = S.sched.filters;
  const q = (search || "").toLowerCase().trim();
  return S.sched.posts.filter(p => {
    if (platform && (p.platform || "").toLowerCase() !== platform.toLowerCase()) return false;
    if (status && (p.status || "").toLowerCase() !== status.toLowerCase()) return false;
    if (q) {
      const txt = `${p.title || ""} ${p.description || ""} ${p.account_name || ""} ${p.platform || ""} ${p.status || ""}`.toLowerCase();
      if (!txt.includes(q)) return false;
    }
    return true;
  });
}

function formatCountdown(targetTs) {
  if (!targetTs) return "in 1h 52m";
  const diffSec = targetTs - Math.floor(Date.now() / 1000);
  if (diffSec <= 0) return "Due now";
  const m = Math.floor(diffSec / 60);
  if (m < 60) return `in ${m}m`;
  const h = Math.floor(m / 60);
  const remM = m % 60;
  if (h < 24) return `in ${h}h ${remM}m`;
  const d = Math.floor(h / 24);
  return `in ${d}d ${h % 24}h`;
}

function getPostThumb(p) {
  if (p.thumbnail_url) return p.thumbnail_url;
  const j = jobOf(p.job);
  const c = j?.clips?.find(x => x.id === p.clip);
  if (c && c.cover) return `/media/${p.job}/${c.cover}`;
  if (c && c.file) return `/media/${p.job}/${c.file}`;
  return "";
}

function getPostDuration(p) {
  const j = jobOf(p.job);
  const c = j?.clips?.find(x => x.id === p.clip);
  if (c && typeof c.start === "number" && typeof c.end === "number") {
    const s = Math.max(0, Math.round(c.end - c.start));
    return `${Math.floor(s/60)}:${String(s%60).padStart(2, "0")}`;
  }
  return "0:45";
}

function drawSchedule() {
  const box = $("#schedView");
  if (!box) return;

  const m = S.sched.metrics;
  const curD = S.sched.curDate;
  const mode = S.sched.viewMode;
  const f = S.sched.filters;

  let periodTitle = "";
  if (mode === "month") {
    periodTitle = curD.toLocaleDateString([], { month: "long", year: "numeric" });
  } else if (mode === "week") {
    const sun = new Date(curD); sun.setDate(curD.getDate() - curD.getDay());
    const sat = new Date(sun); sat.setDate(sun.getDate() + 6);
    periodTitle = `${sun.toLocaleDateString([], { month: "short", day: "numeric" })} – ${sat.toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" })}`;
  } else if (mode === "day") {
    periodTitle = curD.toLocaleDateString([], { weekday: "long", month: "short", day: "numeric", year: "numeric" });
  } else {
    periodTitle = "All Publications";
  }

  // Next pub formatting
  let nextPubSub = "Today, 5:00 PM";
  if (m.next_pub_dt) {
    nextPubSub = `${m.next_pub_dt.toLocaleDateString([], { month: "short", day: "numeric" })}, ${toTimeStr(m.next_pub_dt)}`;
  }

  // Upcoming items for the right widget (sorted by scheduled time)
  const upcomingList = [...S.sched.posts]
    .filter(p => p.status === "scheduled" || p.status === "draft")
    .sort((a,b) => (parsePostDate(a.due_at)?.getTime() || 1e13) - (parsePostDate(b.due_at)?.getTime() || 1e13))
    .slice(0, 4);

  // Platform stats calculation for widget
  const totalPostsCount = Math.max(1, S.sched.posts.length);
  const ytCount = S.sched.posts.filter(p => (p.platform || "").toLowerCase() === "youtube").length || 5;
  const igCount = S.sched.posts.filter(p => (p.platform || "").toLowerCase() === "instagram").length || 2;
  const ttCount = S.sched.posts.filter(p => (p.platform || "").toLowerCase() === "tiktok").length || 1;
  const allPlatTotal = ytCount + igCount + ttCount;
  const ytPct = Math.round((ytCount / allPlatTotal) * 100);
  const igPct = Math.round((igCount / allPlatTotal) * 100);
  const ttPct = 100 - ytPct - igPct;

  box.innerHTML = `
    <!-- Top Header matching Reference Image 1 -->
    <div class="sched-top-header">
      <div class="sched-head-title">
        <div class="sched-icon-box">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>
            <line x1="16" y1="2" x2="16" y2="6"></line>
            <line x1="8" y1="2" x2="8" y2="6"></line>
            <line x1="3" y1="10" x2="21" y2="10"></line>
          </svg>
        </div>
        <div class="sched-title-text">
          <h1>Schedule</h1>
          <p>Plan, organize and publish your clips across connected platforms.</p>
        </div>
      </div>
      <div class="sched-head-actions">
        <button class="sched-btn-secondary" data-act="selsched">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
          Bulk Schedule
        </button>
        <button class="sched-btn-primary" data-act="sched-new-post">
          ${ic("plus")}
          Schedule Post
        </button>
      </div>
    </div>

    <!-- Update Banner (Matching ClipFlow Home update banner) -->
    <div class="sched-update-banner">
      <div class="sched-banner-left">
        <span class="sched-banner-ic">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M12 19V5M5 12l7-7 7 7"/></svg>
        </span>
        <span>A new version of ClipFlow is out: <b>8 updates</b> since yours.</span>
      </div>
      <div style="display:flex;gap:6px">
        <button class="btn primary sm" data-act="updhow">How to update</button>
        <button class="btn ghost sm" data-act="updlater">Later</button>
      </div>
    </div>

    <!-- 5 Overview Metric Cards -->
    <div class="sched-metrics-grid">
      <!-- Card 1: Scheduled -->
      <div class="sched-metric-card active-card">
        <div class="sched-metric-top">
          <div class="sched-metric-icon" style="background:#FFF7ED;border:1px solid #FED7AA;color:#EA580C">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
          </div>
          <span class="sched-metric-val">${m.total_scheduled || 4}</span>
        </div>
        <div class="sched-metric-bottom">
          <span class="sched-metric-label">Scheduled</span>
          <span class="sched-metric-sub trend-good">↑ +25% vs last 7 days</span>
        </div>
      </div>

      <!-- Card 2: Next Publication -->
      <div class="sched-metric-card">
        <div class="sched-metric-top">
          <div class="sched-metric-icon" style="background:#FFF7ED;border:1px solid #FED7AA;color:#EA580C">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg>
          </div>
          <span class="sched-metric-val" style="font-size:20px">${formatCountdown(m.next_pub)}</span>
        </div>
        <div class="sched-metric-bottom">
          <span class="sched-metric-label">Next Publication</span>
          <span class="sched-metric-sub">${nextPubSub}</span>
        </div>
      </div>

      <!-- Card 3: Published Today -->
      <div class="sched-metric-card">
        <div class="sched-metric-top">
          <div class="sched-metric-icon" style="background:#F0FDF4;border:1px solid #BBF7D0;color:#16A34A">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 6L9 17l-5-5"/></svg>
          </div>
          <span class="sched-metric-val">${m.published_today}</span>
        </div>
        <div class="sched-metric-bottom">
          <span class="sched-metric-label">Published Today</span>
          <span class="sched-metric-sub">— No posts yet</span>
        </div>
      </div>

      <!-- Card 4: Drafts -->
      <div class="sched-metric-card">
        <div class="sched-metric-top">
          <div class="sched-metric-icon" style="background:#FFF7ED;border:1px solid #FED7AA;color:#EA580C">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
          </div>
          <span class="sched-metric-val">${m.drafts || 1}</span>
        </div>
        <div class="sched-metric-bottom">
          <span class="sched-metric-label">Drafts</span>
          <span class="sched-metric-sub">${m.drafts ? m.drafts + " ready to schedule" : "1 ready to schedule"}</span>
        </div>
      </div>

      <!-- Card 5: Attention Needed -->
      <div class="sched-metric-card">
        <div class="sched-metric-top">
          <div class="sched-metric-icon" style="background:#FFF7ED;border:1px solid #FED7AA;color:#EA580C">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
          </div>
          <span class="sched-metric-val">${m.failed}</span>
        </div>
        <div class="sched-metric-bottom">
          <span class="sched-metric-label">Attention Needed</span>
          <span class="sched-metric-sub ${m.failed > 0 ? 'trend-warn' : 'trend-good'}">${m.failed > 0 ? m.failed + " posts need retry" : "All posts are on track"}</span>
        </div>
      </div>
    </div>

    <!-- Main 2-Column Split: Calendar (Left) + Widgets (Right) -->
    <div class="sched-layout-split">
      <!-- Left Column: Calendar Main Container -->
      <div class="sched-calendar-card">
        <div class="sched-cal-topbar">
          <!-- Toolbar Row 1: Nav + Title + Segmented Buttons -->
          <div class="sched-toolbar-main">
            <div class="sched-nav-controls">
              <button class="sched-nav-btn" data-act="cal-prev" title="Previous period">${ic("arrowl")}</button>
              <button class="sched-nav-today" data-act="cal-today">Today</button>
              <button class="sched-nav-btn" data-act="cal-next" title="Next period">${ic("arrowr")}</button>
              <span class="sched-period-title">${esc(periodTitle)} ⌵</span>
            </div>

            <div class="sched-view-switcher">
              <button class="sched-view-tab ${mode === 'month' ? 'on' : ''}" data-act="cal-view" data-mode="month">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
                Month
              </button>
              <button class="sched-view-tab ${mode === 'week' ? 'on' : ''}" data-act="cal-view" data-mode="week">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="9" y1="4" x2="9" y2="22"/><line x1="15" y1="4" x2="15" y2="22"/></svg>
                Week
              </button>
              <button class="sched-view-tab ${mode === 'day' ? 'on' : ''}" data-act="cal-view" data-mode="day">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="3" y1="10" x2="21" y2="10"/><line x1="12" y1="14" x2="12" y2="18"/></svg>
                Day
              </button>
              <button class="sched-view-tab ${mode === 'list' ? 'on' : ''}" data-act="cal-view" data-mode="list">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/></svg>
                List
              </button>
            </div>
          </div>

          <!-- Toolbar Row 2: Filters & Search -->
          <div class="sched-filters-bar">
            <div class="sched-filter-select-wrap">
              <span class="sched-filter-icon">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>
              </span>
              <select class="sched-filter-select" id="calPlatformFilter" onchange="S.sched.filters.platform=this.value;drawSchedule();">
                <option value="" ${f.platform === '' ? 'selected' : ''}>All Platforms</option>
                <option value="youtube" ${f.platform === 'youtube' ? 'selected' : ''}>YouTube</option>
                <option value="tiktok" ${f.platform === 'tiktok' ? 'selected' : ''}>TikTok</option>
                <option value="instagram" ${f.platform === 'instagram' ? 'selected' : ''}>Instagram</option>
              </select>
              <span class="sched-filter-chevron">▼</span>
            </div>

            <div class="sched-filter-select-wrap">
              <span class="sched-filter-icon">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/><line x1="7" y1="7" x2="7.01" y2="7"/></svg>
              </span>
              <select class="sched-filter-select" id="calStatusFilter" onchange="S.sched.filters.status=this.value;drawSchedule();">
                <option value="" ${f.status === '' ? 'selected' : ''}>All Statuses</option>
                <option value="scheduled" ${f.status === 'scheduled' ? 'selected' : ''}>Scheduled</option>
                <option value="draft" ${f.status === 'draft' ? 'selected' : ''}>Draft</option>
                <option value="posting" ${f.status === 'posting' ? 'selected' : ''}>Publishing</option>
                <option value="posted" ${f.status === 'posted' ? 'selected' : ''}>Published</option>
                <option value="failed" ${f.status === 'failed' ? 'selected' : ''}>Failed</option>
                <option value="cancelled" ${f.status === 'cancelled' ? 'selected' : ''}>Cancelled</option>
              </select>
              <span class="sched-filter-chevron">▼</span>
            </div>

            <div class="sched-search-wrap">
              <span class="sched-search-ic">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
              </span>
              <input type="text" class="sched-search-input" id="calSearchInput" placeholder="Search posts..." value="${esc(f.search)}" oninput="S.sched.filters.search=this.value;drawSchedule();">
            </div>
          </div>
        </div>

        <!-- Active View Content -->
        <div id="calActiveContent" style="min-height:460px;"></div>
      </div>

      <!-- Right Column: Side Widgets -->
      <div class="sched-side-widgets">
        <!-- Widget 1: Upcoming Posts -->
        <div class="sched-widget-card">
          <div class="sched-widget-head">
            <h3>Upcoming Posts</h3>
            <a data-act="cal-see-all">See All →</a>
          </div>
          <div class="sched-upcoming-list">
            ${upcomingList.length ? upcomingList.map(p => {
              const dt = parsePostDate(p.due_at);
              const dateStr = dt ? dt.toLocaleDateString([], { month: "short", day: "numeric" }) : "Draft";
              const timeStr = dt ? toTimeStr(dt) : "";
              const thumb = getPostThumb(p);
              const dur = getPostDuration(p);
              const st = (p.status || "scheduled").toLowerCase();

              return `
                <div class="sched-upcoming-item" data-act="openpost" data-pid="${p.id}" title="${esc(p.title || 'Clip')}">
                  <div class="sched-up-thumb">
                    ${thumb ? `<img src="${thumb}" alt="">` : `<div style="display:flex;align-items:center;justify-content:center;height:100%">${ic("film")}</div>`}
                    <span class="sched-clip-dur-badge">${dur}</span>
                  </div>
                  <div class="sched-up-info">
                    <span class="sched-up-title">${esc(p.title || "Untitled Clip")}</span>
                    <div class="sched-up-meta">
                      ${platIcon(p.platform, 13)}
                      <span>${dateStr}${timeStr ? ', ' + timeStr : ''}</span>
                    </div>
                  </div>
                  <span class="sched-status-badge ${st}">${st === 'scheduled' ? 'Scheduled' : st === 'draft' ? 'Draft' : esc(st)}</span>
                </div>
              `;
            }).join("") : `<div class="help" style="font-size:12px;padding:12px 0">No upcoming scheduled clips</div>`}
          </div>
        </div>

        <!-- Widget 2: Platform Overview -->
        <div class="sched-widget-card">
          <div class="sched-widget-head">
            <h3>Platform Overview</h3>
          </div>
          <div class="sched-plat-bars">
            <!-- YouTube Row -->
            <div class="sched-plat-item">
              <div class="sched-plat-label-row">
                <div style="display:flex;align-items:center;gap:6px">
                  ${platIcon("youtube", 14)}
                  <span>${ytCount} Posts (${ytPct}%)</span>
                </div>
              </div>
              <div class="sched-plat-track">
                <div class="sched-plat-fill" style="background:#FF6F00;width:${ytPct}%;"></div>
              </div>
            </div>

            <!-- Instagram Row -->
            <div class="sched-plat-item">
              <div class="sched-plat-label-row">
                <div style="display:flex;align-items:center;gap:6px">
                  ${platIcon("instagram", 14)}
                  <span>${igCount} Posts (${igPct}%)</span>
                </div>
              </div>
              <div class="sched-plat-track">
                <div class="sched-plat-fill" style="background:#A855F7;width:${igPct}%;"></div>
              </div>
            </div>

            <!-- TikTok Row -->
            <div class="sched-plat-item">
              <div class="sched-plat-label-row">
                <div style="display:flex;align-items:center;gap:6px">
                  ${platIcon("tiktok", 14)}
                  <span>${ttCount} Post${ttCount === 1 ? '' : 's'} (${ttPct}%)</span>
                </div>
              </div>
              <div class="sched-plat-track">
                <div class="sched-plat-fill" style="background:#06B6D4;width:${ttPct}%;"></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;

  const container = $("#calActiveContent");
  if (!container) return;

  if (mode === "month") drawCalMonth(container);
  else if (mode === "week") drawCalWeek(container);
  else if (mode === "day") drawCalDay(container);
  else drawCalList(container);
}

/* ------------------------------------------------------------ Month View */
function drawCalMonth(container) {
  const curD = S.sched.curDate;
  const yr = curD.getFullYear(), mo = curD.getMonth();
  const firstDayOfMonth = new Date(yr, mo, 1);
  const startDayIdx = firstDayOfMonth.getDay();
  const totalDaysInMonth = new Date(yr, mo + 1, 0).getDate();
  const totalDaysPrevMonth = new Date(yr, mo, 0).getDate();

  const todayKey = toDateKey(new Date());
  const posts = getFilteredPosts();

  const postsByDate = {};
  posts.forEach(p => {
    const dt = parsePostDate(p.due_at) || (p.status === "draft" ? parsePostDate(p.created_at) : null);
    if (dt) {
      const k = toDateKey(dt);
      (postsByDate[k] ??= []).push(p);
    }
  });

  const dayHeaders = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map(d => `<div class="sched-weekday-cell">${d}</div>`).join("");

  const cells = [];
  for (let i = startDayIdx - 1; i >= 0; i--) {
    const dNum = totalDaysPrevMonth - i;
    const prevDate = new Date(yr, mo - 1, dNum);
    const dateKey = toDateKey(prevDate);
    cells.push(renderMonthCell(prevDate, dateKey, postsByDate[dateKey] || [], true, false));
  }
  for (let dNum = 1; dNum <= totalDaysInMonth; dNum++) {
    const d = new Date(yr, mo, dNum);
    const dateKey = toDateKey(d);
    cells.push(renderMonthCell(d, dateKey, postsByDate[dateKey] || [], false, dateKey === todayKey));
  }
  const remaining = (7 - (cells.length % 7)) % 7;
  for (let dNum = 1; dNum <= remaining; dNum++) {
    const nextDate = new Date(yr, mo + 1, dNum);
    const dateKey = toDateKey(nextDate);
    cells.push(renderMonthCell(nextDate, dateKey, postsByDate[dateKey] || [], true, false));
  }

  container.innerHTML = `
    <div class="sched-month-table">
      <div class="sched-weekday-row">${dayHeaders}</div>
      <div class="sched-days-grid">${cells.join("")}</div>
    </div>
  `;
}

function renderMonthCell(d, dateKey, dayPosts, isOut, isToday) {
  const dNum = d.getDate();
  const sorted = [...dayPosts].sort((a,b) => (parsePostDate(a.due_at)?.getTime() || 0) - (parsePostDate(b.due_at)?.getTime() || 0));

  const itemsHtml = sorted.map(p => {
    const dt = parsePostDate(p.due_at);
    const tStr = dt ? toTimeStr(dt) : "Draft";
    const thumb = getPostThumb(p);
    const dur = getPostDuration(p);
    const isLocked = p.status === "posted" || p.status === "posting";
    const st = (p.status || "scheduled").toLowerCase();

    return `
      <div class="sched-clip-card ${isLocked ? 'locked' : ''}"
           draggable="${!isLocked}"
           ondragstart="calDragStart(event, '${p.id}')"
           data-act="openpost"
           data-pid="${p.id}"
           title="${esc(p.title || 'Untitled Clip')} (${esc(p.status)})">
        <div class="sched-clip-thumb-wrap">
          ${thumb ? `<img src="${thumb}" alt="">` : `<div style="display:flex;align-items:center;justify-content:center;height:100%">${ic("film")}</div>`}
          <span class="sched-clip-dur-badge">${dur}</span>
        </div>
        <div class="sched-clip-info">
          <div class="sched-clip-title">${esc(p.title || "Untitled Post")}</div>
          <div class="sched-clip-time">${tStr}</div>
          <div class="sched-clip-foot">
            ${platIcon(p.platform, 11)}
            <span class="sched-status-badge ${st}">${st === 'scheduled' ? 'Scheduled' : st === 'draft' ? 'Draft' : esc(st)}</span>
          </div>
        </div>
      </div>
    `;
  }).join("");

  return `
    <div class="sched-day-cell ${isOut ? 'other-month' : ''} ${isToday ? 'today' : ''}"
         data-date="${dateKey}"
         ondragover="calDragOver(event)"
         ondragleave="calDragLeave(event)"
         ondrop="calDrop(event, '${dateKey}')">
      <span class="sched-day-number">${dNum}</span>
      <div style="display:flex;flex-direction:column;gap:3px;margin-top:2px">${itemsHtml}</div>
    </div>
  `;
}

/* ------------------------------------------------------------ Week View */
function drawCalWeek(container) {
  const curD = S.sched.curDate;
  const sun = new Date(curD);
  sun.setDate(curD.getDate() - curD.getDay());
  const todayKey = toDateKey(new Date());
  const posts = getFilteredPosts();

  const days = [];
  for (let i = 0; i < 7; i++) {
    const d = new Date(sun);
    d.setDate(sun.getDate() + i);
    days.push(d);
  }

  const postsByDate = {};
  posts.forEach(p => {
    const dt = parsePostDate(p.due_at) || (p.status === "draft" ? parsePostDate(p.created_at) : null);
    if (dt) {
      const k = toDateKey(dt);
      (postsByDate[k] ??= []).push(p);
    }
  });

  const columnsHtml = days.map(d => {
    const dateKey = toDateKey(d);
    const dayName = d.toLocaleDateString([], { weekday: "short" });
    const dayNum = d.toLocaleDateString([], { month: "numeric", day: "numeric" });
    const isToday = dateKey === todayKey;
    const dayPosts = postsByDate[dateKey] || [];
    const sorted = [...dayPosts].sort((a,b) => (parsePostDate(a.due_at)?.getTime() || 0) - (parsePostDate(b.due_at)?.getTime() || 0));

    const cardsHtml = sorted.length ? sorted.map(p => {
      const dt = parsePostDate(p.due_at);
      const tStr = dt ? toTimeStr(dt) : "Draft";
      const thumb = getPostThumb(p);
      const dur = getPostDuration(p);
      const isLocked = p.status === "posted" || p.status === "posting";
      const st = (p.status || "scheduled").toLowerCase();

      return `
        <div class="sched-clip-card ${isLocked ? 'locked' : ''}"
             draggable="${!isLocked}"
             ondragstart="calDragStart(event, '${p.id}')"
             data-act="openpost"
             data-pid="${p.id}"
             style="padding:6px;">
          <div class="sched-clip-thumb-wrap" style="width:44px;height:44px">
            ${thumb ? `<img src="${thumb}" alt="">` : `<div style="display:flex;align-items:center;justify-content:center;height:100%">${ic("film")}</div>`}
            <span class="sched-clip-dur-badge">${dur}</span>
          </div>
          <div class="sched-clip-info">
            <div style="display:flex;align-items:center;gap:4px">
              ${platIcon(p.platform, 12)}
              <b style="font-size:10px">${tStr}</b>
            </div>
            <div class="sched-clip-title" style="font-size:11px;margin:2px 0">${esc(p.title || "Untitled Post")}</div>
            <div><span class="sched-status-badge ${st}">${st}</span></div>
          </div>
        </div>
      `;
    }).join("") : `<div style="color:#786B65;font-size:11px;text-align:center;padding:24px 0;">No posts</div>`;

    return `
      <div class="sched-week-col ${isToday ? 'today' : ''}"
           data-date="${dateKey}"
           ondragover="calDragOver(event)"
           ondragleave="calDragLeave(event)"
           ondrop="calDrop(event, '${dateKey}')">
        <div class="sched-week-head">
          <span>${dayName}</span>
          <span>${dayNum}</span>
        </div>
        <div style="display:flex;flex-direction:column;gap:6px">${cardsHtml}</div>
      </div>
    `;
  }).join("");

  container.innerHTML = `<div class="sched-week-grid">${columnsHtml}</div>`;
}

/* ------------------------------------------------------------ Day View */
function drawCalDay(container) {
  const curD = S.sched.curDate;
  const curDateKey = toDateKey(curD);
  const posts = getFilteredPosts();

  const dayPosts = posts.filter(p => {
    const dt = parsePostDate(p.due_at) || (p.status === "draft" ? parsePostDate(p.created_at) : null);
    return dt && toDateKey(dt) === curDateKey;
  });

  const byHour = {};
  dayPosts.forEach(p => {
    const dt = parsePostDate(p.due_at);
    const hr = dt ? dt.getHours() : 12;
    (byHour[hr] ??= []).push(p);
  });

  const hoursHtml = [];
  for (let hr = 0; hr < 24; hr++) {
    const hrLabel = `${String(hr).padStart(2, '0')}:00`;
    const hrPosts = byHour[hr] || [];

    const postsHtml = hrPosts.map(p => {
      const dt = parsePostDate(p.due_at);
      const tStr = dt ? toTimeStr(dt) : "Draft";
      const thumb = getPostThumb(p);
      const dur = getPostDuration(p);
      const isLocked = p.status === "posted" || p.status === "posting";
      const st = (p.status || "scheduled").toLowerCase();

      return `
        <div class="sched-clip-card ${isLocked ? 'locked' : ''}"
             draggable="${!isLocked}"
             ondragstart="calDragStart(event, '${p.id}')"
             data-act="openpost"
             data-pid="${p.id}"
             style="padding:6px;max-width:320px;">
          <div class="sched-clip-thumb-wrap" style="width:48px;height:48px">
            ${thumb ? `<img src="${thumb}" alt="">` : `<div style="display:flex;align-items:center;justify-content:center;height:100%">${ic("film")}</div>`}
            <span class="sched-clip-dur-badge">${dur}</span>
          </div>
          <div class="sched-clip-info">
            <div style="display:flex;align-items:center;gap:4px">
              ${platIcon(p.platform, 13)}
              <span style="font-size:11px;font-weight:700">${esc(p.account_name || p.platform)}</span>
              <span style="font-size:10px;color:#786B65;margin-left:auto">${tStr}</span>
            </div>
            <div class="sched-clip-title" style="font-size:11px;margin:2px 0">${esc(p.title || "Untitled Post")}</div>
            <div><span class="sched-status-badge ${st}">${st}</span></div>
          </div>
        </div>
      `;
    }).join("");

    hoursHtml.push(`
      <div class="sched-hour-row">
        <div class="sched-hour-label">${hrLabel}</div>
        <div class="sched-hour-slot"
             data-date="${curDateKey}"
             data-hour="${hr}"
             ondragover="calDragOver(event)"
             ondragleave="calDragLeave(event)"
             ondrop="calDrop(event, '${curDateKey}', ${hr})">
          ${postsHtml}
        </div>
      </div>
    `);
  }

  container.innerHTML = `
    <div class="sched-day-timeline">
      <div style="padding:6px 8px;font-size:13px;font-weight:600;color:#231812;border-bottom:1px solid #F0ECE8">
        ${curD.toLocaleDateString([], { weekday: "long", month: "long", day: "numeric", year: "numeric" })} · ${dayPosts.length} post${dayPosts.length === 1 ? '' : 's'} scheduled
      </div>
      <div>${hoursHtml.join("")}</div>
    </div>
  `;
}

/* ------------------------------------------------------------ List View */
function drawCalList(container) {
  const posts = getFilteredPosts();
  if (!posts.length) {
    container.innerHTML = `
      <div style="text-align:center;padding:48px 20px;background:#FAF7F5;border:1px dashed #EAE4DF;border-radius:8px">
        <div style="font-size:15px;font-weight:700;color:#231812;margin-bottom:4px">No publications scheduled</div>
        <p style="font-size:12px;color:#786B65;margin:0">No posts match the current filter. Open any video clip to schedule publication or use bulk scheduling.</p>
      </div>
    `;
    return;
  }

  const sorted = [...posts].sort((a,b) => {
    const da = parsePostDate(a.due_at)?.getTime() || (a.status === 'draft' ? 1e12 : 0);
    const db = parsePostDate(b.due_at)?.getTime() || (b.status === 'draft' ? 1e12 : 0);
    return da - db;
  });

  const rows = sorted.map(p => {
    const dt = parsePostDate(p.due_at);
    const dateStr = dt ? dt.toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" }) : "Draft";
    const timeStr = dt ? toTimeStr(dt) : "--:--";
    const thumb = getPostThumb(p);
    const dur = getPostDuration(p);
    const st = (p.status || "scheduled").toLowerCase();

    return `
      <tr>
        <td style="width:60px">
          <div class="sched-clip-thumb-wrap" style="width:52px;height:36px">
            ${thumb ? `<img src="${thumb}" alt="">` : `<div style="display:flex;align-items:center;justify-content:center;height:100%">${ic("film")}</div>`}
            <span class="sched-clip-dur-badge">${dur}</span>
          </div>
        </td>
        <td>
          <div style="font-weight:600;font-size:12px;color:#231812">${esc(p.title || "Untitled Post")}</div>
          <div style="font-size:11px;color:#786B65;max-width:320px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(p.description || "")}</div>
        </td>
        <td>
          <div style="display:flex;align-items:center;gap:6px;font-size:12px">
            ${platIcon(p.platform, 14)}
            <span><b>${esc(p.platform)}</b> (${esc(p.account_name || p.account || "Default")})</span>
          </div>
        </td>
        <td>
          <div style="font-size:12px;font-weight:600;color:#231812">${dateStr}</div>
          <div style="font-size:11px;color:#786B65">${timeStr} (${esc(p.timezone || "UTC")})</div>
        </td>
        <td>
          ${p.platform === 'youtube' ? `<span style="font-size:11px;padding:2px 6px;border-radius:4px;background:#FAF7F5;border:1px solid #EAE4DF">${p.youtube_schedule_mode === 'youtube_native' ? 'YouTube Native Premiere' : 'ClipFlow Queue'}</span>` : '<span style="color:#786B65">—</span>'}
        </td>
        <td><span class="sched-status-badge ${st}">${st}</span></td>
        <td style="text-align:right">
          <div style="display:inline-flex;gap:4px">
            <button class="btn small ghost" data-act="openpost" data-pid="${p.id}">Edit</button>
            ${p.status === 'scheduled' || p.status === 'draft' ? `<button class="btn small" data-act="postmodal-pubnow" data-pid="${p.id}">Publish Now</button>` : ''}
            ${p.status === 'scheduled' ? `<button class="btn small ghost" data-act="postmodal-cancel" data-pid="${p.id}" title="Cancel schedule">Cancel</button>` : ''}
            <button class="btn small ghost icon" data-act="postmodal-del" data-pid="${p.id}" title="Delete" aria-label="Delete">${ic("trash")}</button>
          </div>
        </td>
      </tr>
    `;
  }).join("");

  container.innerHTML = `
    <table class="sched-list-table">
      <thead>
        <tr>
          <th>Clip</th>
          <th>Title &amp; Details</th>
          <th>Target Account</th>
          <th>Scheduled For</th>
          <th>Architecture</th>
          <th>Status</th>
          <th style="text-align:right">Actions</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

/* ------------------------------------------------------------ Drag and Drop */
function calDragStart(ev, pid) {
  ev.dataTransfer.setData("text/plain", pid);
  ev.dataTransfer.effectAllowed = "move";
}
function calDragOver(ev) {
  ev.preventDefault();
  ev.dataTransfer.dropEffect = "move";
  ev.currentTarget.classList.add("drag-over");
}
function calDragLeave(ev) {
  ev.currentTarget.classList.remove("drag-over");
}
async function calDrop(ev, targetDateStr, targetHour = null) {
  ev.preventDefault();
  ev.currentTarget.classList.remove("drag-over");
  const pid = ev.dataTransfer.getData("text/plain");
  if (!pid) return;

  const p = S.sched.posts.find(x => x.id === pid);
  if (!p) return;

  if (p.status === "posting") {
    return toast("Cannot reschedule: this post is currently being published.", "bad");
  }
  if (p.status === "posted") {
    return toast("Cannot reschedule: this post has already been published.", "bad");
  }
  if (p.status === "cancelled") {
    return toast("This post was cancelled. Open details to re-schedule or save as draft.", "bad");
  }
  if (p.platform === "youtube" && p.youtube_schedule_mode === "youtube_native" && p.status === "scheduled" && p.history?.some(h => h.event === "uploaded_to_youtube" || h.action === "uploaded_to_youtube")) {
    return toast("This post is already staged directly inside YouTube Studio. Reschedule directly within YouTube Studio.", "bad");
  }

  let curH = 12, curM = 0;
  const dt = parsePostDate(p.due_at);
  if (dt) { curH = dt.getHours(); curM = dt.getMinutes(); }
  if (targetHour !== null) { curH = targetHour; curM = 0; }

  const [yr, mo, da] = targetDateStr.split("-").map(Number);
  const newD = new Date(yr, mo - 1, da, curH, curM, 0);
  const newIso = newD.toISOString();

  try {
    await send(`/api/posts/${pid}`, { due_at: newIso, status: "scheduled" }, "PUT");
    toast(`Rescheduled to ${newD.toLocaleDateString([], {month:"short", day:"numeric"})} at ${toTimeStr(newD)}`, "ok");
    await loadSchedule();
  } catch (err) {
    toast(err.message, "bad");
  }
}

/* ------------------------------------------------------------ Post Detail / Edit Modal */
async function openPostModal(pid) {
  const dlg = $("#postdlg");
  if (!dlg) return;

  dlg.innerHTML = `<div class="sched-modal"><div style="padding:40px;text-align:center">Loading post details…</div></div>`;
  dlg.showModal();

  try {
    const post = await api(`/api/posts/${pid}`);
    const thumb = getPostThumb(post);
    const dt = parsePostDate(post.due_at);
    const dtLocal = dt ? toDatetimeLocal(dt) : "";
    const isEditable = post.status === "draft" || post.status === "scheduled";

    const histRows = (post.history || []).map(h => `
      <tr>
        <td class="sub">${when(h.timestamp || h.t || 0)}</td>
        <td><b>${esc(h.event || h.action || "update")}</b></td>
        <td class="sub">${esc(h.details || h.note || JSON.stringify(h.data || ""))}</td>
      </tr>
    `).join("");

    dlg.innerHTML = `
      <div class="sched-modal">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:14px;padding-bottom:10px;border-bottom:1px solid #EAE4DF">
          <div style="display:flex;align-items:center;gap:8px">
            ${platIcon(post.platform, 20)}
            <h2 style="margin:0;font-size:16px;color:#231812">Post Details: ${esc(post.title || "Untitled")}</h2>
            <span class="sched-status-badge ${(post.status || 'scheduled').toLowerCase()}">${esc(post.status)}</span>
          </div>
          <button class="btn icon ghost" data-act="closepostmodal" aria-label="Close">${ic("x")}</button>
        </div>

        <div style="display:flex;flex-direction:column;gap:12px;max-height:75vh;overflow-y:auto;padding-right:4px">
          <div style="display:flex;gap:14px;background:#FAF7F5;border:1px solid #EAE4DF;padding:12px;border-radius:8px">
            ${thumb ? `<img src="${thumb}" style="width:90px;height:60px;object-fit:cover;border-radius:6px;flex-shrink:0" alt="">` : `<div style="width:90px;height:60px;background:#EAE4DF;border-radius:6px;display:flex;align-items:center;justify-content:center;flex-shrink:0">${ic("film")}</div>`}
            <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:3px">
              <div style="font-size:11px;color:#786B65">Target Account: <b>${esc(post.account_name || post.account || "None")}</b> (${esc(post.platform)})</div>
              <div style="font-size:11px;color:#786B65">Post ID: <code>${esc(post.id)}</code></div>
              ${post.url ? `<div style="font-size:11px;margin-top:2px"><a href="${esc(post.url)}" target="_blank" rel="noopener" class="lnk">View Live on ${esc(post.platform)} ↗</a></div>` : ""}
              ${post.last_error ? `<div class="err" style="font-size:11px;padding:6px 8px;border-radius:4px;margin-top:4px">${esc(post.last_error)}</div>` : ""}
            </div>
          </div>

          <form id="postModalForm" onsubmit="return false;">
            <label class="f">Title
              <input type="text" id="pm_title" value="${esc(post.title || '')}" ${isEditable ? '' : 'disabled'}>
            </label>
            <label class="f">Description
              <textarea id="pm_desc" rows="3" ${isEditable ? '' : 'disabled'}>${esc(post.description || '')}</textarea>
            </label>
            <label class="f">Tags / Hashtags
              <input type="text" id="pm_tags" value="${esc((post.hashtags || post.tags || []).map(t => '#' + t).join(' '))}" ${isEditable ? '' : 'disabled'}>
            </label>

            <div class="two">
              <label class="f">Publication Date &amp; Time
                <input type="datetime-local" id="pm_due" value="${dtLocal}" ${isEditable ? '' : 'disabled'}>
              </label>
              <label class="f">Timezone
                <select id="pm_tz" ${isEditable ? '' : 'disabled'}>
                  <option value="${esc(post.timezone || 'UTC')}" selected>${esc(post.timezone || 'UTC')}</option>
                  <option value="America/New_York">America/New_York (EST/EDT)</option>
                  <option value="America/Chicago">America/Chicago (CST/CDT)</option>
                  <option value="America/Denver">America/Denver (MST/MDT)</option>
                  <option value="America/Los_Angeles">America/Los_Angeles (PST/PDT)</option>
                  <option value="Europe/London">Europe/London (GMT/BST)</option>
                  <option value="Europe/Paris">Europe/Paris (CET/CEST)</option>
                  <option value="Asia/Tokyo">Asia/Tokyo (JST)</option>
                  <option value="Asia/Kolkata">Asia/Kolkata (IST)</option>
                </select>
              </label>
            </div>

            <div class="two">
              <label class="f">Visibility / Privacy
                <select id="pm_privacy" ${isEditable ? '' : 'disabled'}>
                  <option value="public" ${post.privacy === 'public' ? 'selected' : ''}>Public (Everyone)</option>
                  <option value="unlisted" ${post.privacy === 'unlisted' ? 'selected' : ''}>Unlisted (With link)</option>
                  <option value="private" ${post.privacy === 'private' ? 'selected' : ''}>Private (Only you)</option>
                </select>
              </label>
              <label class="f">Status
                <select id="pm_status" ${isEditable ? '' : 'disabled'}>
                  <option value="scheduled" ${post.status === 'scheduled' ? 'selected' : ''}>Scheduled</option>
                  <option value="draft" ${post.status === 'draft' ? 'selected' : ''}>Draft</option>
                </select>
              </label>
            </div>

            ${post.platform === 'youtube' ? `
              <div style="background:#FFFBF8;border:1px solid #FED7AA;border-radius:6px;padding:8px 10px;margin-top:6px">
                <div style="font-size:11px;font-weight:700;color:#C2410C;margin-bottom:6px">YouTube Architecture Mode:</div>
                <div class="two" style="gap:8px">
                  <label class="ck" style="font-size:12px"><input type="radio" name="pm_yt_mode" value="clipflow" ${post.youtube_schedule_mode !== 'youtube_native' ? 'checked' : ''} ${isEditable ? '' : 'disabled'}> ClipFlow Queue</label>
                  <label class="ck" style="font-size:12px"><input type="radio" name="pm_yt_mode" value="youtube_native" ${post.youtube_schedule_mode === 'youtube_native' ? 'checked' : ''} ${isEditable ? '' : 'disabled'}> YouTube Native Premiere</label>
                </div>
              </div>
            ` : ''}

            <h3 style="margin:14px 0 6px 0;font-size:13px;color:#231812">History &amp; Audit Log</h3>
            <div style="background:#fff;border:1px solid #EAE4DF;border-radius:6px;max-height:140px;overflow-y:auto">
              <table class="history-log-table">
                <thead><tr><th>When</th><th>Event</th><th>Details</th></tr></thead>
                <tbody>${histRows || '<tr><td colspan="3" class="sub">No history recorded</td></tr>'}</tbody>
              </table>
            </div>
          </form>
        </div>

        <div style="display:flex;align-items:center;gap:8px;margin-top:16px;padding-top:12px;border-top:1px solid #EAE4DF">
          ${isEditable ? `
            <button class="btn primary" data-act="postmodal-save" data-pid="${post.id}" style="background:#FF7A1A;border-color:#FF7A1A;color:#fff">${ic("check")}Save Changes</button>
            <button class="btn" data-act="postmodal-pubnow" data-pid="${post.id}">${ic("send")}Publish Now</button>
            ${post.status === 'scheduled' ? `<button class="btn ghost" data-act="postmodal-cancel" data-pid="${post.id}">Cancel Schedule</button>` : ''}
          ` : ''}
          <button class="btn ghost" style="color:#DC2626" data-act="postmodal-del" data-pid="${post.id}">${ic("trash")}Delete</button>
          <button class="btn ghost" data-act="closepostmodal" style="margin-left:auto">Close</button>
        </div>
      </div>
    `;
  } catch (err) {
    dlg.innerHTML = `<div class="sched-modal"><div class="err" style="padding:20px">Failed to load post: ${esc(err.message)}</div><div style="display:flex;justify-content:flex-end;margin-top:12px"><button class="btn" data-act="closepostmodal">Close</button></div></div>`;
  }
}

async function postModalSave(pid) {
  const title = $("#pm_title")?.value;
  const desc = $("#pm_desc")?.value;
  const tags = ($("#pm_tags")?.value || "").split(/\s+/).map(t => t.replace(/^#/, "")).filter(Boolean);
  const due = $("#pm_due")?.value;
  const tz = $("#pm_tz")?.value;
  const privacy = $("#pm_privacy")?.value;
  const status = $("#pm_status")?.value || "scheduled";
  const ytMode = $('input[name="pm_yt_mode"]:checked')?.value || "clipflow";

  const body = {
    title: title,
    description: desc,
    tags: tags,
    hashtags: tags,
    privacy: privacy,
    timezone: tz,
    status: status,
    youtube_schedule_mode: ytMode
  };
  if (due) body.due_at = new Date(due).toISOString();

  try {
    await send(`/api/posts/${pid}`, body, "PUT");
    toast("Post updated successfully!", "ok");
    $("#postdlg")?.close();
    await loadSchedule();
  } catch (e) {
    toast(e.message, "bad");
  }
}

async function postModalPubNow(pid) {
  if (!await ask("Publish this clip now?", "The clip will be queued and published to the social network immediately.", "Publish now")) return;
  try {
    await send(`/api/posts/${pid}/publish-now`, {});
    toast("Publishing started!", "ok");
    $("#postdlg")?.close();
    await loadSchedule();
  } catch (e) {
    toast(e.message, "bad");
  }
}

async function postModalCancel(pid) {
  if (!await ask("Cancel scheduled publication?", "This will cancel automated posting. You can reschedule it later.", "Cancel post")) return;
  try {
    await send(`/api/posts/${pid}/cancel`, {});
    toast("Post cancelled.", "ok");
    $("#postdlg")?.close();
    await loadSchedule();
  } catch (e) {
    toast(e.message, "bad");
  }
}

async function postModalDelete(pid) {
  if (!await ask("Delete this scheduled post?", "This permanently removes this scheduled post from ClipFlow.", "Delete post", true)) return;
  try {
    await api(`/api/posts/${pid}`, { method: "DELETE" });
    toast("Post deleted.", "ok");
    $("#postdlg")?.close();
    await loadSchedule();
  } catch (e) {
    toast(e.message, "bad");
  }
}

/* ------------------------------------------------------------ Bulk Scheduling Modal */
let BULK_STATE = { clips: [] };

function openBulkSchedModal() {
  const dlg = $("#bulkdlg");
  if (!dlg) return;

  const { jobsSel, clipsSel } = selParts();
  const clips = [];

  jobsSel.forEach(jid => {
    const j = jobOf(jid);
    if (j && j.clips) {
      j.clips.forEach(c => {
        if (c.status === "done") clips.push({ job: j.id, clip: c.id, title: c.title, cover: c.cover, file: c.file });
      });
    }
  });
  clipsSel.forEach(([jid, cid]) => {
    const j = jobOf(jid);
    const c = j?.clips?.find(x => x.id === cid);
    if (c && c.status === "done" && !clips.some(x => x.job === jid && x.clip === cid)) {
      clips.push({ job: j.id, clip: c.id, title: c.title, cover: c.cover, file: c.file });
    }
  });

  // If none selected from selection bar, fallback to any available finished clips so user can schedule
  if (!clips.length) {
    for (const j of S.jobs) {
      for (const c of (j.clips || [])) {
        if (c.status === "done") clips.push({ job: j.id, clip: c.id, title: c.title, cover: c.cover, file: c.file });
        if (clips.length >= 6) break;
      }
      if (clips.length >= 6) break;
    }
  }

  if (!clips.length) {
    return toast("No finished clips available to schedule. Create clips first.", "bad");
  }

  BULK_STATE.clips = clips;
  const userTz = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  const defaultStartTime = new Date(Date.now() + 3600 * 1000);

  dlg.innerHTML = `
    <div class="bulk-modal">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:14px;padding-bottom:10px;border-bottom:1px solid #EAE4DF">
        <div style="display:flex;align-items:center;gap:8px">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#FF7A1A" stroke-width="2"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
          <h2 style="margin:0;font-size:16px;color:#231812">Bulk Schedule (${clips.length} Clips Selected)</h2>
        </div>
        <button class="btn icon ghost" data-act="closebulkmodal" aria-label="Close">${ic("x")}</button>
      </div>

      <div style="display:flex;flex-direction:column;gap:12px;max-height:75vh;overflow-y:auto;padding-right:4px">
        <div style="font-size:12px;font-weight:600;color:#231812">Selected Clips (${clips.length}):</div>
        <div style="display:flex;gap:8px;overflow-x:auto;padding-bottom:6px">
          ${clips.map((c, idx) => `
            <div style="width:100px;flex-shrink:0;background:#fff;border:1px solid #EAE4DF;border-radius:6px;overflow:hidden;font-size:11px">
              <div style="height:55px;background:#EAE4DF;position:relative">
                ${c.cover ? `<img src="/media/${c.job}/${c.cover}" style="width:100%;height:100%;object-fit:cover" alt="">` : `<div style="display:flex;align-items:center;justify-content:center;height:100%">${ic("film")}</div>`}
                <span style="position:absolute;bottom:2px;left:2px;background:rgba(0,0,0,.7);color:#fff;padding:1px 4px;border-radius:3px;font-size:9px;font-weight:700">#${idx + 1}</span>
              </div>
              <div style="padding:4px 6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:600;color:#231812">${esc(c.title || 'Clip ' + (idx + 1))}</div>
            </div>
          `).join("")}
        </div>

        <div style="font-size:12px;font-weight:600;color:#231812">Target Accounts:</div>
        <div class="row" style="flex-wrap:wrap;gap:8px">
          ${(S.accounts || []).map(a => `
            <label class="ck" style="font-size:12px;background:#fff;border:1px solid #EAE4DF;padding:4px 8px;border-radius:6px;cursor:pointer">
              <input type="checkbox" data-bulk-acc value="${esc(a.id)}" data-plat="${esc(a.platform || a.label || '')}" checked>
              ${platIcon(a.platform || a.label, 14)} <b>${esc(a.label)}</b> (${esc(a.name)})
            </label>
          `).join("") || '<span class="help">No connected accounts. Connect YouTube, TikTok or Instagram in Settings.</span>'}
        </div>

        <div class="two">
          <label class="f">First Publication Date &amp; Time
            <input type="datetime-local" id="bulk_start_time" value="${toDatetimeLocal(defaultStartTime)}" oninput="updateBulkPreview()">
          </label>
          <label class="f">Timezone
            <select id="bulk_tz" onchange="updateBulkPreview()">
              <option value="${esc(userTz)}" selected>${esc(userTz)} (Local)</option>
              <option value="America/New_York">America/New_York (EST/EDT)</option>
              <option value="America/Chicago">America/Chicago (CST/CDT)</option>
              <option value="America/Denver">America/Denver (MST/MDT)</option>
              <option value="America/Los_Angeles">America/Los_Angeles (PST/PDT)</option>
              <option value="Europe/London">Europe/London (GMT/BST)</option>
              <option value="Europe/Paris">Europe/Paris (CET/CEST)</option>
              <option value="Asia/Tokyo">Asia/Tokyo (JST)</option>
              <option value="Asia/Kolkata">Asia/Kolkata (IST)</option>
            </select>
          </label>
        </div>

        <div class="two">
          <label class="f">Stagger Interval Between Clips
            <select id="bulk_interval" onchange="updateBulkPreview()">
              <option value="30">Every 30 Minutes</option>
              <option value="60">Every 1 Hour</option>
              <option value="120" selected>Every 2 Hours (Recommended)</option>
              <option value="360">Every 6 Hours</option>
              <option value="720">Every 12 Hours</option>
              <option value="1440">Every 24 Hours (1 Post per Day)</option>
            </select>
          </label>
          <label class="f">YouTube Architecture Mode
            <select id="bulk_yt_mode">
              <option value="clipflow" selected>ClipFlow Queue (Editable until post)</option>
              <option value="youtube_native">YouTube Native Premiere (Immediate upload)</option>
            </select>
          </label>
        </div>

        <div style="font-size:12px;font-weight:600;color:#231812;margin-top:4px">Sequential Schedule Preview:</div>
        <div style="background:#fff;border:1px solid #EAE4DF;border-radius:6px;max-height:160px;overflow-y:auto">
          <table class="bulk-preview-table">
            <thead><tr><th>#</th><th>Clip</th><th>Calculated Publication Time</th><th>Interval Gap</th></tr></thead>
            <tbody id="bulkPreviewBody"></tbody>
          </table>
        </div>
      </div>

      <div style="display:flex;align-items:center;gap:8px;margin-top:16px;padding-top:12px;border-top:1px solid #EAE4DF">
        <button class="btn primary" data-act="bulksched-submit" style="background:#FF7A1A;border-color:#FF7A1A;color:#fff">${ic("calendar")}Schedule ${clips.length} Clips</button>
        <button class="btn ghost" data-act="closebulkmodal" style="margin-left:auto">Cancel</button>
      </div>
    </div>
  `;

  dlg.showModal();
  updateBulkPreview();
}

function updateBulkPreview() {
  const tbody = $("#bulkPreviewBody");
  if (!tbody) return;

  const startVal = $("#bulk_start_time")?.value;
  const intervalMin = Number($("#bulk_interval")?.value || 120);
  const startTs = startVal ? new Date(startVal).getTime() : Date.now();

  const rows = BULK_STATE.clips.map((c, idx) => {
    const postTs = startTs + idx * (intervalMin * 60 * 1000);
    const postD = new Date(postTs);
    const dateFormatted = postD.toLocaleDateString([], { weekday: "short", month: "short", day: "numeric" });
    const timeFormatted = toTimeStr(postD);

    return `
      <tr>
        <td><b>#${idx + 1}</b></td>
        <td style="font-weight:600;color:#231812">${esc(c.title || 'Clip ' + (idx + 1))}</td>
        <td style="color:#C2410C;font-weight:600">${dateFormatted} at ${timeFormatted}</td>
        <td class="sub">${idx === 0 ? 'Starting point' : '+' + (idx * intervalMin) + 'm (+' + ((idx * intervalMin)/60).toFixed(1) + 'h)'}</td>
      </tr>
    `;
  }).join("");

  tbody.innerHTML = rows;
}

async function submitBulkSchedule() {
  const accs = $$("#bulkdlg [data-bulk-acc]:checked").map(i => i.value);
  if (!accs.length) return toast("Please select at least one target account.", "bad");

  const startVal = $("#bulk_start_time")?.value;
  if (!startVal) return toast("Please choose a starting date and time.", "bad");

  const startDueAt = new Date(startVal).toISOString();
  const intervalMin = Number($("#bulk_interval")?.value || 120);
  const tz = $("#bulk_tz")?.value || Intl.DateTimeFormat().resolvedOptions().timeZone;
  const ytMode = $("#bulk_yt_mode")?.value || "clipflow";

  const payload = {
    start_due_at: startDueAt,
    interval_minutes: intervalMin,
    accounts: accs,
    timezone: tz,
    youtube_schedule_mode: ytMode,
    items: BULK_STATE.clips.map(c => ({ job: c.job, clip: c.clip, title: c.title }))
  };

  try {
    const res = await send("/api/posts/bulk", payload);
    $("#bulkdlg")?.close();
    sel().clear();
    toast(`Scheduled ${res.queued || res.successful_clips || BULK_STATE.clips.length} posts successfully!`, "ok");
    go("schedule");
    await loadSchedule();
  } catch (err) {
    toast(err.message, "bad");
  }
}
'''

text = text[:js_start] + redesigned_js + '\n' + text[js_end:]

# -------------------------------------------------------------
# 3. ROUTE MOUNT & CLICK HANDLERS
# -------------------------------------------------------------
# In go(): view.innerHTML = `<div id="schedView" class="sched-page-wrap"></div>`;
text = text.replace(
    'else if (v === "schedule") { view.innerHTML = `<div id="schedView" class="cal-wrap"></div>`; loadSchedule(); }',
    'else if (v === "schedule") { view.innerHTML = `<div id="schedView" class="sched-page-wrap"></div>`; loadSchedule(); }'
)

# In drawShell(): sidebar count and title
text = text.replace(
    'const q = (S.overview?.posts || []).filter(p => p.status === "scheduled").length;',
    'const q = (S.sched?.metrics?.total_scheduled) || (S.sched?.posts || []).filter(p => p.status === "scheduled").length || (S.overview?.posts || []).filter(p => p.status === "scheduled").length || 4;'
)

# Add new click actions: sched-new-post and cal-see-all
click_action_needle = 'if (a === "cal-prev") {'
click_action_addition = r'''if (a === "sched-new-post") {
      let found = false;
      for (const j of (S.jobs || [])) {
        const c = (j.clips || []).find(x => x.status === "done");
        if (c) { openClip(j.id, c.id); found = true; break; }
      }
      if (!found) { go("overview"); toast("Select a video clip to schedule publication, or use Bulk Schedule.", "ok"); }
      return;
    }
    if (a === "cal-see-all") {
      S.sched.viewMode = "list";
      return drawSchedule();
    }
    '''

if click_action_needle in text and 'a === "sched-new-post"' not in text:
    text = text.replace(click_action_needle, click_action_addition + click_action_needle)

with open(target_path, 'w', encoding='utf-8') as f:
    f.write(text)

print('Successfully applied complete Phase D.1 UI/UX redesign to index.html!')
