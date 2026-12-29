
      
      (() => {
        'use strict';

        const pendingEvents = [];
        const MAX_QUEUED_EVENTS = 100;

        
        function flushPending() {
          const count = window.goatcounter?.count;
          if (typeof count !== 'function') return;
          while (pendingEvents.length) count(pendingEvents.shift());
        }

        function sendEvent(path, title, details = {}) {
          if (!/^[a-z0-9/_-]+$/.test(path)) return;
          const event = {
            path,
            title: cleanTitle(title),
            event: true,
            no_session: true
          };

          if (typeof window.goatcounter?.count === 'function') {
            flushPending();
            window.goatcounter.count(event);
          } else if (pendingEvents.length < MAX_QUEUED_EVENTS) {
            pendingEvents.push(event);
          }

          if (typeof window.gtag === 'function') {
            const category = path.split('/')[0];
            if (['click', 'view', 'result', 'engagement'].includes(category)) {
              window.gtag('event', `portfolio_${category}`, {
                interaction_path: path,
                interaction_name: cleanTitle(title),
                interaction_category: category,
                ...details
              });
            }
          }
        }

        function cleanTitle(value) {
          return String(value || '').replace(/\s+/g, ' ').trim().slice(0, 110);
        }

        function shortId(value) {
          return String(value || '').toLowerCase().replace(/[^a-z0-9_-]/g, '').slice(0, 50);
        }

        
        function trackClicks() {
          const evidenceLinks = [...document.querySelectorAll('.evidence-link, .evidence-links a')];
          const evidenceIds = new WeakMap();
          evidenceLinks.forEach((link, index) => {
            const caseTitle = link.closest('.stage, .other')?.querySelector('h3')?.textContent;
            const title = cleanTitle(caseTitle ? `${caseTitle} · ${link.textContent}` : link.textContent);
            const id = shortId(link.dataset.analyticsId || String(index + 1).padStart(2, '0'));
            evidenceIds.set(link, { id, title });
          });

          document.addEventListener('click', (event) => {
            const el = event.target.closest('a, button, summary');
            if (!el) return;

            if (el.matches('.design-jump')) {
              sendEvent(`click/design-link/${shortId(el.dataset.analyticsId || 'design')}`, `설계·프로젝트 이동 · ${cleanTitle(el.textContent)}`);
              return;
            }

            if (el.matches('.design-tab')) {
              const project = shortId(el.dataset.project);
              const view = shortId(el.dataset.view);
              sendEvent(`click/design-view/${project}/${view}`, `설계 관점 · ${cleanTitle(el.textContent)}`, {design_project: project, design_view: view});
              return;
            }

            if (el.matches('.navlinks a')) {
              const destination = shortId((el.getAttribute('href') || '').replace(/^#/, ''));
              if (destination) sendEvent(`click/menu/${destination}`, `상단 메뉴 · ${cleanTitle(el.textContent)}`);
              return;
            }

            if (el.matches('.project-link')) {
              const destination = shortId((el.getAttribute('href') || '').replace(/^#/, ''));
              if (destination) sendEvent(`click/project-card/${destination}`, `프로젝트 카드 · ${cleanTitle(el.querySelector('h3')?.textContent)}`);
              return;
            }

            if (el.matches('.return-top')) {
              sendEvent('click/navigation/back-to-top', '처음으로 돌아가기');
              return;
            }

            if (evidenceIds.has(el)) {
              const item = evidenceIds.get(el);
              sendEvent(`click/evidence/${item.id}`, `증빙 자료 · ${item.title}`);
              return;
            }

            if (el.matches('.mail-link')) {
              sendEvent('click/contact/gmail', 'Gmail에서 메일 작성 클릭');
              return;
            }

            if (el.matches('.mail-default')) {
              sendEvent('click/contact/default-mail-app', '기본 메일 앱으로 열기 클릭');
              return;
            }

            if (el.matches('#copy-email')) {
              sendEvent('click/contact/copy-attempt', '이메일 주소 복사 버튼 클릭');
              return;
            }


          }, { passive: true });
        }

        
        function trackVisibleContent() {
          if (typeof IntersectionObserver !== 'function') return;
          const candidates = [];
          const add = (target, path, title) => {
            if (target) candidates.push({ target, path, title });
          };

          const sections = [
            'about', 'projects', 'finance', 'mirero', 'douzone',
            'additional-experience', 'architecture', 'skills', 'contact'
          ];
          sections.forEach(id => {
            const heading = document.getElementById(id)?.querySelector('h2');
            add(heading, `view/section/${id}`, `섹션 노출 · ${cleanTitle(heading?.textContent)}`);
          });

          document.querySelectorAll('article.stage').forEach((stage, index) => {
            const heading = stage.querySelector('h3');
            const group = shortId(stage.closest('section[id]')?.id || 'other');
            const match = heading?.textContent.match(/^\s*\d{2}-(\d+)\./);
            const number = match ? match[1].padStart(2, '0') : String(index + 1).padStart(2, '0');
            add(heading, `view/project/${group}/${number}`, `프로젝트 노출 · ${cleanTitle(heading?.textContent)}`);
          });

          document.querySelectorAll('.item[data-analytics-view]').forEach(item => {
            const group = shortId(item.closest('section[id]')?.id || 'other');
            const key = shortId(item.dataset.analyticsView);
            const heading = item.querySelector('strong');
            if (key) add(item, `view/detail/${group}/${key}`, `보완 항목 노출 · ${cleanTitle(heading?.textContent)}`);
          });

          document.querySelectorAll('article.other').forEach((card, index) => {
            const heading = card.querySelector('h3');
            add(heading, `view/other/${String(index + 1).padStart(2, '0')}`, `기타 경력 노출 · ${cleanTitle(heading?.textContent)}`);
          });

          document.querySelectorAll('.arch-case').forEach((card, index) => {
            const heading = card.querySelector('h3');
            const key = shortId(card.id || String(index + 1).padStart(2, '0'));
            add(heading, `view/architecture/${key}`, `설계 사례 노출 · ${cleanTitle(heading?.textContent)}`);
          });

          const data = new WeakMap();
          const observed = new Set();
          const timers = new Map();
          const completed = new WeakSet();
          const observer = new IntersectionObserver(entries => {
            for (const entry of entries) {
              const el = entry.target;
              if (completed.has(el)) continue;
              if (entry.intersectionRatio >= 0.5 && !document.hidden) {
                observed.add(el);
                if (!timers.has(el)) {
                  timers.set(el, setTimeout(() => {
                    timers.delete(el);
                    if (observed.has(el) && !document.hidden && !completed.has(el)) {
                      completed.add(el);
                      const item = data.get(el);
                      sendEvent(item.path, item.title);
                      observer.unobserve(el);
                      observed.delete(el);
                    }
                  }, 1200));
                }
              } else {
                observed.delete(el);
                if (timers.has(el)) clearTimeout(timers.get(el));
                timers.delete(el);
              }
            }
          }, { threshold: [0, 0.5, 1] });

          for (const item of candidates) {
            data.set(item.target, item);
            observer.observe(item.target);
          }

          document.addEventListener('visibilitychange', () => {
            if (!document.hidden) return;
            observed.clear();
            for (const timer of timers.values()) clearTimeout(timer);
            timers.clear();
          });
        }

        
        function trackEngagementMilestones() {
          const milestones = [15, 30, 60, 120];
          const counted = new Set();
          let activeSeconds = 0;
          setInterval(() => {
            if (document.hidden || !document.hasFocus()) return;
            activeSeconds += 1;
            for (const seconds of milestones) {
              if (activeSeconds >= seconds && !counted.has(seconds)) {
                counted.add(seconds);
                sendEvent(`engagement/active/${seconds}s`, `활성 화면 유지 ${seconds}초 도달`);
              }
            }
          }, 1000);
        }

        
        function diagramAnalyticsId(params, caseElement) {
          const legacy = {'stt-structure':'design-stt','mms-services':'design-mms-flow','mms-module-classes':'design-mms-module'};
          return shortId(legacy[params.diagram_key] || params.diagram_key || caseElement?.id || 'unknown');
        }

        window.PortfolioAnalytics = Object.freeze({
          track(name, params = {}) {
            if (name === 'language_change') {
              const lang = params.language === 'en' ? 'en' : 'ko';
              sendEvent(`click/language/${lang}`, `언어 선택 · ${lang}`, { language: lang });
              return;
            }
            if (name === 'contact_action') {
              if (params.action_name === 'email_copy_success') {
                sendEvent('result/contact/copy-success', '이메일 주소 복사 성공');
              } else if (params.action_name === 'email_copy_failed') {
                sendEvent('result/contact/copy-failed', '이메일 주소 복사 실패');
              }
              return;
            }

            if (name === 'view_diagram') {
              const caseElement = [...document.querySelectorAll('.arch-case')]
                .find(card => cleanTitle(card.querySelector('h3')?.textContent) === cleanTitle(params.diagram_name));
              const key = diagramAnalyticsId(params, caseElement);
              sendEvent(`click/diagram/open/${key}`, `설계도 확대 · ${cleanTitle(params.diagram_name)}`, { diagram_key: params.diagram_key, open_method: params.open_method });
              return;
            }

            if (name === 'diagram_zoom') {
              const zoomAction = shortId(params.zoom_action || 'unknown');
              const caseElement = [...document.querySelectorAll('.arch-case')]
                .find(card => cleanTitle(card.querySelector('h3')?.textContent) === cleanTitle(params.diagram_name));
              sendEvent(`click/diagram/zoom/${diagramAnalyticsId(params, caseElement)}/${zoomAction}`, `구조도 확대 조절 · ${cleanTitle(params.diagram_name)} · ${zoomAction}`, { zoom_percent: params.zoom_percent });
              return;
            }
            if (name === 'project_details') {
              const state = params.detail_state === 'open' ? 'open' : 'close';
              sendEvent(`engagement/project/details/${shortId(params.detail_key)}/${state}`, `프로젝트 설계 상세 ${state}`, { detail_key: params.detail_key, detail_state: state });
              return;
            }
            if (name === 'diagram_details') {
              const caseElement = [...document.querySelectorAll('.arch-case')]
                .find(card => cleanTitle(card.querySelector('h3')?.textContent) === cleanTitle(params.diagram_name));
              const state = params.detail_state === 'open' ? 'open' : 'close';
              sendEvent(`engagement/diagram/details/${diagramAnalyticsId(params, caseElement)}/${state}`, `설계 상세 ${state} · ${cleanTitle(params.diagram_name)}`, { diagram_key: params.diagram_key, detail_state: state });
              return;
            }
            if (name === 'diagram_pan') {
              const caseElement = [...document.querySelectorAll('.arch-case')]
                .find(card => cleanTitle(card.querySelector('h3')?.textContent) === cleanTitle(params.diagram_name));
              sendEvent(`engagement/diagram/pan/${diagramAnalyticsId(params, caseElement)}`, `구조도 드래그 이동 · ${cleanTitle(params.diagram_name)}`, { diagram_key: params.diagram_key, input_method: params.input_method });
              return;
            }
            if (name === 'diagram_close') {
              sendEvent('click/diagram/close', `설계도 닫기 · ${cleanTitle(params.diagram_name)}`);
              return;
            }

            if (name === 'diagram_engagement') {
              const seconds = Math.max(0, Number(params.duration_seconds) || 0);
              const bucket = seconds >= 60 ? '60plus' : seconds >= 30 ? '30-59' : seconds >= 10 ? '10-29' : '02-09';
              sendEvent(`engagement/diagram/${bucket}`, `설계도 확대 유지 · ${bucket}초`);
            }
          }
        });

        function initialize() {
          trackClicks();
          trackVisibleContent();
          trackEngagementMilestones();
          flushPending();
        }

        window.addEventListener('load', flushPending, { once: true });
        if (document.readyState === 'loading') {
          document.addEventListener('DOMContentLoaded', initialize, { once: true });
        } else {
          initialize();
        }
      })();
