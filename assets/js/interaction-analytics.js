
      
      (() => {
        'use strict';
      
        function track(eventName, parameters) {
          window.PortfolioAnalytics?.track(eventName, parameters);
        }
      
        function initializeEmailCopy() {
          const button = document.getElementById('copy-email');
          const feedback = document.getElementById('mail-message');
          const address = document.getElementById('email-address');
      
          if (!button || !feedback || !address) {
            return;
          }
          let feedbackTimer;
      
          button.addEventListener('click', async () => {
            const email = address.textContent.trim();
            let copied = false;
      
            if (navigator.clipboard && window.isSecureContext) {
              try {
                await navigator.clipboard.writeText(email);
                copied = true;
              } catch (_) {
              }
            }
      
            if (!copied) {
              const field = document.createElement('textarea');
              field.value = email;
              field.readOnly = true;
              field.style.position = 'fixed';
              field.style.opacity = '0';
              document.body.appendChild(field);
              field.focus();
              field.select();
      
              try {
                copied = document.execCommand('copy');
              } catch (_) {
              } finally {
                field.remove();
              }
            }
      
            if (copied) {
              button.dataset.copied = 'true';
              feedback.classList.remove('is-error');
              feedback.textContent = window.PortfolioI18n?.t('이메일 주소가 복사되었습니다.') || '이메일 주소가 복사되었습니다.';
              track('contact_action', { action_name: 'email_copy_success' });
            } else {
              button.dataset.copied = 'false';
              feedback.classList.add('is-error');
              const range = document.createRange();
              range.selectNodeContents(address);
              const selection = window.getSelection();
              selection.removeAllRanges();
              selection.addRange(range);
              feedback.textContent = window.PortfolioI18n?.t('주소가 선택되었습니다. Ctrl+C를 눌러 복사하세요.') || '주소가 선택되었습니다. Ctrl+C를 눌러 복사하세요.';
              track('contact_action', { action_name: 'email_copy_failed' });
            }
            clearTimeout(feedbackTimer);
            if (copied) feedbackTimer = setTimeout(() => {
              button.dataset.copied = 'false';
              feedback.textContent = '';
            }, 2500);
          });
        }
      
        function initializeDiagramViewer() {
          document.querySelectorAll('.arch-more').forEach(detail => {
            detail.addEventListener('toggle', () => {
              const name = detail.closest('.arch-case')?.querySelector('h3')?.textContent.trim() || '';
              track('diagram_details', { diagram_name: name, diagram_key: detail.dataset.diagramKey, detail_state: detail.open ? 'open' : 'close' });
            });
          });
        }

        function initialize() {
          initializeEmailCopy();
          initializeDiagramViewer();
        }
      
        if (document.readyState === 'loading') {
          document.addEventListener('DOMContentLoaded', initialize, { once: true });
        } else {
          initialize();
        }
      })();
    