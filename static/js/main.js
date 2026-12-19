document.addEventListener('DOMContentLoaded', () => {

    const loadingSpinner = document.getElementById('loading-spinner');

    async function fetchFromBackend(endpoint, body) {
        loadingSpinner.style.display = 'block';
        try {
            const response = await fetch(endpoint, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(body)
            });

            const contentType = response.headers.get('content-type') || '';
            let responseData;

            if (contentType.includes('application/json')) {
                try {
                    responseData = await response.json();
                } catch (_error) {
                    throw new Error(`Máy chủ trả dữ liệu không hợp lệ (HTTP ${response.status}).`);
                }
            } else {
                await response.text();
                throw new Error(`Máy chủ tạm thời không phản hồi đúng định dạng (HTTP ${response.status}).`);
            }

            if (!response.ok) {
                throw new Error(responseData.error || `Lỗi Server: ${response.status}`);
            }
            return responseData;

        } catch (error) {
            console.error(`Lỗi khi gọi ${endpoint}:`, error);
            return { error: error.message };
        } finally {
            loadingSpinner.style.display = 'none';
        }
    }

    function formatAIResponse(text) {
        if (!text) return "";

        const lines = String(text).replace(/\r\n?/g, '\n').split('\n');
        const html = [];

        function formatInline(value) {
            let safeValue = escapeHTML(value);
            safeValue = safeValue.replace(/`([^`]+)`/g, '<code>$1</code>');
            safeValue = safeValue.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
                '<a href="$2" target="_blank" rel="noopener noreferrer" class="text-blue-600 hover:underline">$1</a>');
            safeValue = safeValue.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
            safeValue = safeValue.replace(/__([^_]+)__/g, '<strong>$1</strong>');
            safeValue = safeValue.replace(/(^|[^*])\*([^*]+)\*/g, '$1<em>$2</em>');
            return safeValue;
        }

        for (let index = 0; index < lines.length;) {
            const line = lines[index];

            if (!line.trim()) {
                index++;
                continue;
            }

            if (line.trim().startsWith('```')) {
                index++;
                const codeLines = [];
                while (index < lines.length && !lines[index].trim().startsWith('```')) {
                    codeLines.push(lines[index]);
                    index++;
                }
                if (index < lines.length) index++;
                html.push(`<pre class="bg-gray-800 text-white rounded-md p-4 overflow-x-auto my-4"><code>${escapeHTML(codeLines.join('\n'))}</code></pre>`);
                continue;
            }

            const heading = line.match(/^#{1,3}\s+(.+)$/);
            if (heading) {
                const level = line.match(/^#{1,3}/)[0].length;
                const headingClass = level === 1
                    ? 'text-2xl font-bold mt-6 mb-3'
                    : level === 2
                        ? 'text-xl font-semibold mt-5 mb-2'
                        : 'text-lg font-semibold mt-4 mb-2';
                html.push(`<h${level} class="${headingClass}">${formatInline(heading[1])}</h${level}>`);
                index++;
                continue;
            }

            if (/^[-*]\s+/.test(line)) {
                const items = [];
                while (index < lines.length && /^[-*]\s+/.test(lines[index])) {
                    items.push(`<li>${formatInline(lines[index].replace(/^[-*]\s+/, ''))}</li>`);
                    index++;
                }
                html.push(`<ul class="list-disc list-outside pl-6 my-3 space-y-1">${items.join('')}</ul>`);
                continue;
            }

            if (/^\d+[.)]\s+/.test(line)) {
                const items = [];
                while (index < lines.length && /^\d+[.)]\s+/.test(lines[index])) {
                    items.push(`<li>${formatInline(lines[index].replace(/^\d+[.)]\s+/, ''))}</li>`);
                    index++;
                }
                html.push(`<ol class="list-decimal list-outside pl-6 my-3 space-y-1">${items.join('')}</ol>`);
                continue;
            }

            if (line.startsWith('> ')) {
                const quotes = [];
                while (index < lines.length && lines[index].startsWith('> ')) {
                    quotes.push(formatInline(lines[index].replace(/^>\s*/, '')));
                    index++;
                }
                html.push(`<blockquote class="border-l-4 border-gray-300 pl-4 my-3 italic text-gray-600">${quotes.join('<br>')}</blockquote>`);
                continue;
            }

            const paragraph = [line];
            index++;
            while (index < lines.length
                && lines[index].trim()
                && !/^#{1,3}\s+/.test(lines[index])
                && !/^[-*]\s+/.test(lines[index])
                && !/^\d+[.)]\s+/.test(lines[index])
                && !lines[index].startsWith('> ')
                && !lines[index].trim().startsWith('```')) {
                paragraph.push(lines[index]);
                index++;
            }
            html.push(`<p class="mb-3">${formatInline(paragraph.join(' '))}</p>`);
        }

        return html.join('');
    }

    function displayAIResponse(targetElement, text, sources = []) {
        if (!targetElement) return;
        let html = formatAIResponse(text);

        if (sources && sources.length > 0) {
            html += '<div class="citation">';
            html += '<strong>Nguồn tham khảo (từ Google Search):</strong><ul>';
            sources.forEach(source => {
                html += `<li><a href="${source.uri}" target="_blank" rel="noopener noreferrer">${source.title}</a></li>`;
            });
            html += '</ul></div>';
        }
        
        targetElement.innerHTML = html;
        targetElement.style.display = 'block';
    }

    function escapeHTML(str) {
        if (!str) return "";
        return str.replace(/[&<>"']/g, function(m) {
            return {
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                '"': '&quot;',
                "'": '&#39;'
            }[m];
        });
    }

    const disclaimerModal = document.getElementById('disclaimer-modal');
    const openBtn = document.getElementById('open-disclaimer-btn');
    const closeBtn = document.getElementById('close-disclaimer-btn');

    if (disclaimerModal && openBtn && closeBtn) {
        openBtn.addEventListener('click', () => disclaimerModal.classList.remove('hidden'));
        closeBtn.addEventListener('click', () => disclaimerModal.classList.add('hidden'));
        disclaimerModal.addEventListener('click', (e) => {
            if (e.target === disclaimerModal) {
                disclaimerModal.classList.add('hidden');
            }
        });
    }

    // --- LOGIC CHO TỰ LƯỢNG GIÁ (TRẮC NGHIỆM) ---
    const quizModal = document.getElementById('quiz-modal');
    if (quizModal) {
        const quizBody = document.getElementById('quiz-body');
        const startBtn = document.getElementById('start-quiz-btn'); // Nút ở đầu trang
        const closeQuizBtn = document.getElementById('close-quiz-btn');
        const submitBtn = document.getElementById('submit-quiz-btn'); // ĐÃ SỬA ID
        const retakeBtn = document.getElementById('retake-quiz-btn');
        
        const quizLoading = document.getElementById('quiz-loading');
        const quizForm = document.getElementById('quiz-form');
        const quizResults = document.getElementById('quiz-results');
        const quizScore = document.getElementById('quiz-score');
        const quizSummary = document.getElementById('quiz-summary');
        const quizReview = document.getElementById('quiz-review');
        
        let quizData = []; 

        function resetQuizModal() {
            if (quizLoading) quizLoading.style.display = 'flex'; // Hiện lại loading
            if (quizForm) quizForm.classList.add('hidden');
            if (quizResults) quizResults.classList.add('hidden');
            if (submitBtn) submitBtn.classList.add('hidden');
            if (retakeBtn) retakeBtn.classList.add('hidden');
            
            if (quizForm) quizForm.innerHTML = ''; 
            if (quizReview) quizReview.innerHTML = ''; 
            quizData = [];
        }

        function buildQuizForm(questions) {
            quizData = questions; 
            let formHtml = '';
            
            questions.forEach((q, index) => {
                const optionsHtml = q.options.map((option, i) => `
                    <div class="flex items-center ps-4 border border-gray-200 rounded-lg hover:bg-gray-50">
                        <input id="q${index}_option${i}" type="radio" value="${i}" name="q${index}" class="w-4 h-4 text-blue-600 bg-gray-100 border-gray-300 focus:ring-blue-500">
                        <label for="q${index}_option${i}" class="w-full py-3 ms-2 text-sm font-medium text-gray-700">${escapeHTML(option)}</label>
                    </div>
                `).join('');
                
                formHtml += `
                    <fieldset class="border-t pt-4">
                        <legend class="text-md font-semibold text-gray-800 mb-3">(Câu ${index + 1}) ${escapeHTML(q.question)}</legend>
                        <div class="space-y-2">
                            ${optionsHtml}
                        </div>
                    </fieldset>
                `;
            });
            
            quizForm.innerHTML = formHtml;
        }
        
        function gradeQuiz() {
            const formData = new FormData(quizForm);
            let score = 0;
            let reviewHtml = '';
            let hasWrongAnswers = false;

            quizData.forEach((question, index) => {
                const userAnswer = formData.get(`q${index}`); 
                const correctAnswerIndex = question.correct_answer_index;
                const correctAnswerText = question.options[correctAnswerIndex];

                if (userAnswer !== null && parseInt(userAnswer, 10) === correctAnswerIndex) {
                    score++;
                } else {
                    hasWrongAnswers = true;
                    const userAnswerText = (userAnswer === null) ? "Bạn đã bỏ qua câu này." : `Lựa chọn của bạn: "${escapeHTML(question.options[userAnswer])}"`;
                    
                    reviewHtml += `
                        <div class="p-3 bg-red-50 border border-red-200 rounded-lg">
                            <p class="font-semibold text-red-800">Câu ${index + 1}: ${escapeHTML(question.question)}</p>
                            <p class="text-sm text-gray-700 mt-1">${userAnswerText}</p>
                            <p class="text-sm text-green-700 font-medium mt-1">Đáp án đúng: "${escapeHTML(correctAnswerText)}"</p>
                            <p class="text-sm text-gray-600 mt-1"><em>Giải thích: ${escapeHTML(question.explanation)}</em></p>
                        </div>
                    `;
                }
            });

            if (quizScore) quizScore.textContent = `Kết quả của bạn: ${score} / ${quizData.length}`;
            if (quizSummary) quizSummary.textContent = (score === quizData.length) ? "Tuyệt vời! Bạn đã trả lời đúng tất cả!" : "Hãy xem lại các câu trả lời sai bên dưới.";
            if (quizReview) quizReview.innerHTML = reviewHtml || '<p class="text-center text-green-600">Xin chúc mừng, bạn không sai câu nào!</p>';
            
            if (quizForm) quizForm.classList.add('hidden');
            if (submitBtn) submitBtn.classList.add('hidden');
            if (quizResults) quizResults.classList.remove('hidden');
            if (retakeBtn) retakeBtn.classList.remove('hidden');
            if (quizBody) quizBody.scrollTop = 0;
        }

        const handleStartQuiz = async (e) => {
            e.preventDefault(); 
            const chapterId = e.currentTarget.dataset.chapterId;
            const chapterTitle = e.currentTarget.dataset.chapterTitle;
            
            document.getElementById('quiz-title').textContent = `Lượng giá: ${chapterTitle}`;
            resetQuizModal();
            quizModal.classList.remove('hidden');
            
            try {
                const response = await fetchFromBackend('/api/quiz', { chapterId: chapterId });

                if (response.data && response.data.length > 0) {
                    buildQuizForm(response.data);
                    quizLoading.style.display = 'none'; // Ẩn loading
                    quizForm.classList.remove('hidden');
                    submitBtn.classList.remove('hidden');
                } else {
                    throw new Error(response.error || 'Không nhận được dữ liệu câu hỏi từ AI.');
                }

            } catch (error) {
                console.error('Lỗi khi gọi API Tự lượng giá:', error);
                quizLoading.innerHTML = `<p class="text-red-600 text-center">Lỗi: ${error.message}</p>`;
            }
        };

        if (startBtn) {
            startBtn.addEventListener('click', handleStartQuiz);
        }

        if (closeQuizBtn) {
            closeQuizBtn.addEventListener('click', () => {
                quizModal.classList.add('hidden');
            });
        }
        
        if (submitBtn) {
            submitBtn.addEventListener('click', gradeQuiz);
        }
        
        if (retakeBtn) {
            retakeBtn.addEventListener('click', () => {
                resetQuizModal();
                if (startBtn) startBtn.click();
            });
        }
    }

    // --- LOGIC MỚI CHO BÀI TẬP VẬN DỤNG ---
    const practiceModal = document.getElementById('practice-modal');
    if (practiceModal) {
        const startPracticeBtn = document.getElementById('start-practice-btn'); // Nút ở cuối trang chapter
        const closePracticeBtn = document.getElementById('close-practice-btn');
        const submitPracticeBtn = document.getElementById('submit-practice-btn');
        const retakePracticeBtn = document.getElementById('retake-practice-btn');

        const practiceLoading = document.getElementById('practice-loading');
        const practiceContent = document.getElementById('practice-content');
        const practiceProblem = document.getElementById('practice-problem');
        const practiceAnswer = document.getElementById('practice-answer');
        const practiceFeedback = document.getElementById('practice-feedback');
        
        let currentPracticeProblem = {}; // Lưu đề bài AI tạo ra

        function resetPracticeModal() {
            practiceLoading.style.display = 'flex';
            practiceContent.classList.add('hidden');
            practiceFeedback.classList.add('hidden');
            submitPracticeBtn.classList.add('hidden');
            retakePracticeBtn.classList.add('hidden');
            practiceAnswer.value = '';
            currentPracticeProblem = {};
        }

        const handleStartPractice = async (e) => {
            e.preventDefault();
            const chapterId = e.currentTarget.dataset.chapterId;
            const chapterTitle = e.currentTarget.dataset.chapterTitle;

            document.getElementById('practice-title').textContent = `Bài tập Vận dụng: ${chapterTitle}`;
            resetPracticeModal();
            practiceModal.classList.remove('hidden');

            try {
                const response = await fetchFromBackend('/api/practice_exercise', { 
                    action: 'get_problem',
                    chapterId: chapterId 
                });

                if (response.data) {
                    currentPracticeProblem = response.data; // Lưu đề bài
                    practiceProblem.innerHTML = `
                        <strong>Tình huống:</strong>
                        <p>${escapeHTML(response.data.tinh_huong)}</p>
                        <strong>Dữ liệu mô phỏng (Mocking Dataset):</strong>
                        <pre>${escapeHTML(response.data.du_lieu_mo_phong)}</pre>
                        <strong>Yêu cầu:</strong>
                        <p class="font-semibold">${escapeHTML(response.data.cau_hoi)}</p>
                    `;
                    practiceLoading.style.display = 'none';
                    practiceContent.classList.remove('hidden');
                    submitPracticeBtn.classList.remove('hidden');
                } else {
                    throw new Error(response.error || 'Không nhận được dữ liệu bài tập từ AI.');
                }
            } catch (error) {
                console.error('Lỗi khi gọi API Bài tập Vận dụng:', error);
                practiceLoading.innerHTML = `<p class="text-red-600 text-center">Lỗi: ${error.message}</p>`;
            }
        };
        
        if (startPracticeBtn) {
            startPracticeBtn.addEventListener('click', handleStartPractice);
        }

        if (closePracticeBtn) {
            closePracticeBtn.addEventListener('click', () => {
                practiceModal.classList.add('hidden');
            });
        }

        if (submitPracticeBtn) {
            submitPracticeBtn.addEventListener('click', async () => {
                const userAnswer = practiceAnswer.value.trim();
                if (userAnswer.length < 5) {
                    alert("Vui lòng diễn giải câu trả lời của bạn chi tiết hơn.");
                    return;
                }

                practiceFeedback.innerHTML = '<p class="text-gray-500">AI đang chấm bài và đưa ra phản hồi...</p>';
                practiceFeedback.classList.remove('hidden');
                submitPracticeBtn.classList.add('hidden');

                const response = await fetchFromBackend('/api/practice_exercise', { 
                    action: 'submit_feedback',
                    chapterId: startPracticeBtn.dataset.chapterId, // Lấy ID từ nút gốc
                    problem: currentPracticeProblem,
                    user_answer: userAnswer
                });

                if (response.text) {
                    displayAIResponse(practiceFeedback, response.text);
                } else {
                    displayAIResponse(practiceFeedback, `<p class="text-red-600">Lỗi khi nhận phản hồi: ${response.error}</p>`);
                }
                retakePracticeBtn.classList.remove('hidden');
            });
        }
        
        if (retakePracticeBtn) {
            retakePracticeBtn.addEventListener('click', () => {
                resetPracticeModal();
                if (startPracticeBtn) startPracticeBtn.click(); // Tải bài tập mới
            });
        }
    }

    // --- CÁC LOGIC KHÁC (Proposal, Tools, Assistant, Ethics) ---
    
    const proposalResponseEl = document.getElementById('proposal-ai-response');
    if (proposalResponseEl) {
        document.querySelectorAll('.btn-proposal-ai').forEach(button => {
            button.addEventListener('click', async () => {
                const step = button.dataset.step;
                
                const context = {
                    title: document.getElementById('proposal-title').value,
                    problem: document.getElementById('proposal-problem').value,
                    litReview: document.getElementById('proposal-lit-review').value,
                    general: document.getElementById('proposal-general').value,
                    specific: document.getElementById('proposal-specific').value,
                    methods: document.getElementById('proposal-methods').value,
                    variables: document.getElementById('proposal-variables').value, 
                    sample: document.getElementById('proposal-sample').value,
                    analysis: document.getElementById('proposal-analysis').value,
                    ethics: document.getElementById('proposal-ethics').value,
                    references: document.getElementById('proposal-references').value,
                };

                proposalResponseEl.innerHTML = '<p class="text-gray-500">AI đang suy nghĩ...</p>';
                proposalResponseEl.style.display = 'block';

                const response = await fetchFromBackend('/api/proposal', { step: step, context: context });

                if (response.text) {
                    displayAIResponse(proposalResponseEl, response.text, response.sources);
                } else {
                    displayAIResponse(proposalResponseEl, `<p class="text-red-600">Lỗi: ${response.error}</p>`);
                }
            });
        });

        const printBtn = document.getElementById('print-proposal-btn');
        if (printBtn) {
            printBtn.addEventListener('click', () => {
                window.print();
            });
        }
    }

    const toolTabs = document.querySelectorAll('.tool-tab-button');
    const toolTabContents = document.querySelectorAll('.tool-tab-content');

    if (toolTabs.length > 0) {
        toolTabs.forEach(tab => {
            tab.addEventListener('click', () => {
                const targetTab = tab.dataset.tab;
                toolTabs.forEach(t => { t.classList.remove('tab-active'); t.classList.add('tab-inactive'); });
                tab.classList.add('tab-active'); tab.classList.remove('tab-inactive');
                
                toolTabContents.forEach(content => {
                    content.classList.toggle('active', content.id === targetTab);
                    content.classList.toggle('hidden', content.id !== targetTab);
                });
            });
        });
        
        const firstTabContent = document.querySelector('.tool-tab-content.active');
        if (firstTabContent) {
            firstTabContent.classList.remove('hidden');
        } else if (document.querySelector('.tool-tab-content')) {
            // Nếu không có tab nào active, active tab đầu tiên
             document.querySelector('.tool-tab-button')?.classList.add('tab-active');
             document.querySelector('.tool-tab-button')?.classList.remove('tab-inactive');
             document.querySelector('.tool-tab-content')?.classList.add('active');
             document.querySelector('.tool-tab-content')?.classList.remove('hidden');
        }
    
        const btnAdvisor = document.getElementById('btn-run-advisor');
        if (btnAdvisor) {
            btnAdvisor.addEventListener('click', async () => {
                const payload = {
                    goal: document.getElementById('advisor-goal').value,
                    groups: document.getElementById('advisor-groups').value,
                    varType: document.getElementById('advisor-var').value,
                    dist: document.getElementById('advisor-dist').value,
                };
                const responseEl = document.getElementById('advisor-ai-response');

                if (!payload.goal) {
                    responseEl.innerHTML = '<p class="text-red-600">Vui lòng chọn mục tiêu phân tích.</p>';
                    return;
                }
                responseEl.innerHTML = '<p class="text-gray-500">AI đang tra cứu Chương 11...</p>';
                
                const response = await fetchFromBackend('/api/advisor', payload);
                displayAIResponse(responseEl, response.text, response.sources);
            });
        }

        const btnGrader = document.getElementById('btn-run-grader');
        if (btnGrader) {
            btnGrader.addEventListener('click', async () => {
                const payload = {
                    section: document.getElementById('grader-section').value,
                    text: document.getElementById('grader-text').value,
                };
                const responseEl = document.getElementById('grader-ai-response');
                
                if (payload.text.length < 50) {
                    responseEl.innerHTML = '<p class="text-red-600">Vui lòng nhập ít nhất 50 ký tự để AI có thể góp ý.</p>';
                    responseEl.style.display = 'block';
                    return;
                }
                responseEl.innerHTML = '<p class="text-gray-500">AI đang đọc và phản biện...</p>';
                responseEl.style.display = 'block';

                const response = await fetchFromBackend('/api/grader', payload);
                displayAIResponse(responseEl, response.text, response.sources);
            });
        }

        const btnScenario = document.getElementById('btn-run-scenario');
        if (btnScenario) {
            btnScenario.addEventListener('click', async () => {
                const responseEl = document.getElementById('scenario-ai-response');
                responseEl.innerHTML = '<p class="text-gray-500">AI đang xây dựng tình huống...</p>';
                responseEl.style.display = 'block';

                const response = await fetchFromBackend('/api/scenario', {});
                displayAIResponse(responseEl, response.text, response.sources);
            });
        }
    }

    const chatWindow = document.getElementById('chat-window');
    const chatInput = document.getElementById('chat-input');
    const chatSendBtn = document.getElementById('btn-send-chat');

    if (chatWindow) {
        const assistantForm = document.getElementById('assistant-form');
        const clearChatBtn = document.getElementById('clear-chat-btn');

        assistantForm?.addEventListener('submit', (event) => {
            event.preventDefault();
            handleChatSend();
        });

        chatInput.addEventListener('keydown', (event) => {
            if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                assistantForm?.requestSubmit();
            }
        });

        document.querySelectorAll('.prompt-button').forEach((button) => {
            button.addEventListener('click', () => {
                chatInput.value = button.dataset.prompt || '';
                chatInput.focus();
            });
        });

        clearChatBtn?.addEventListener('click', () => {
            chatWindow.innerHTML = `
                <article class="chat-message assistant-message">
                    <div class="message-label">Hệ thống khóa học</div>
                    <p>Bạn có thể hỏi về khái niệm, quy trình nghiên cứu, phân tích dữ liệu, SPSS hoặc cấu trúc báo cáo khoa học.</p>
                </article>`;
        });

        async function handleChatSend() {
            const userQuery = chatInput.value.trim();
            if (userQuery === "") return;

            chatWindow.innerHTML += `
                <article class="chat-message user-message">
                    <div class="message-label">Câu hỏi</div>
                    <p>${escapeHTML(userQuery)}</p>
                </article>`;
            
            chatInput.value = "";
            chatWindow.scrollTop = chatWindow.scrollHeight;

            chatWindow.innerHTML += `
                <article id="ai-typing" class="chat-message assistant-message">
                    <div class="message-label">Đang tra cứu</div>
                    <p>Đang tổng hợp nội dung phù hợp...</p>
                </article>`;
            chatWindow.scrollTop = chatWindow.scrollHeight;

            const response = await fetchFromBackend('/api/assistant', { query: userQuery });

            const typingIndicator = document.getElementById('ai-typing');
            if (typingIndicator) typingIndicator.remove();

            let aiResponseHTML = `
                <article class="chat-message assistant-message">
                    <div class="message-label">Phản hồi hỗ trợ</div>
                    <div class="ai-response text-sm text-gray-800">
                        ${formatAIResponse(response.text || response.error)}
                    </div>`;

            if (response.sources && response.sources.length > 0) {
                aiResponseHTML += '<div class="citation mt-3 pt-2 border-t border-gray-300">';
                aiResponseHTML += '<strong class="text-xs text-gray-600">Nguồn tham khảo (từ Google Search):</strong><ul class="text-xs list-disc pl-4">';
                response.sources.forEach(source => {
                    aiResponseHTML += `<li><a href="${source.uri}" target="_blank" rel="noopener noreferrer" class="text-blue-600 hover:underline">${escapeHTML(source.title)}</a></li>`;
                });
                aiResponseHTML += '</ul></div>';
            }
            
            aiResponseHTML += `</article>`;
            chatWindow.innerHTML += aiResponseHTML;
            chatWindow.scrollTop = chatWindow.scrollHeight;
        }
    }
    
    const ethicsChatWindow = document.getElementById('ethics-chat-window');
    const ethicsChatInput = document.getElementById('ethics-chat-input');
    const ethicsChatSendBtn = document.getElementById('btn-send-ethics-chat');
    const ethicsChatForm = document.getElementById('ethics-chat-form');

    if (ethicsChatWindow && ethicsChatForm) {
        
        ethicsChatForm.addEventListener('submit', (e) => {
             e.preventDefault();
             handleEthicsChatSend();
        });

        async function handleEthicsChatSend() {
            const userQuery = ethicsChatInput.value.trim();
            if (userQuery === "") return;

            ethicsChatWindow.innerHTML += `
                <div class="flex justify-end">
                    <div class="bg-blue-100 p-3 rounded-lg rounded-br-none shadow-sm max-w-[80%]">
                        <p class="text-sm text-gray-800">${escapeHTML(userQuery)}</p>
                    </div>
                </div>`;
            
            ethicsChatInput.value = "";
            ethicsChatWindow.scrollTop = ethicsChatWindow.scrollHeight;

            ethicsChatWindow.innerHTML += `
                <div id="ai-ethics-typing" class="flex items-start space-x-3">
                    <div class="flex-shrink-0 w-10 h-10 bg-blue-600 rounded-full flex items-center justify-center">
                        <i class='bx bxs-shield-check text-2xl text-white'></i>
                    </div>
                    <div class="bg-gray-200 p-3 rounded-lg rounded-tl-none shadow-sm">
                        <p class="text-sm text-gray-500 italic">AI đang suy nghĩ...</p>
                    </div>
                </div>`;
            ethicsChatWindow.scrollTop = ethicsChatWindow.scrollHeight;

            const response = await fetchFromBackend('/api/ethics_chat', { query: userQuery });

            const typingIndicator = document.getElementById('ai-ethics-typing');
            if (typingIndicator) typingIndicator.remove();

            let aiResponseHTML = `
                <div class="flex items-start space-x-3">
                    <div class="flex-shrink-0 w-10 h-10 bg-blue-600 rounded-full flex items-center justify-center">
                        <i class='bx bxs-shield-check text-2xl text-white'></i>
                    </div>
                    <div class="bg-gray-200 p-3 rounded-lg rounded-tl-none shadow-sm max-w-[80%]">
                        <div class="ai-response text-sm text-gray-800">
                            ${formatAIResponse(response.text || response.error)}
                        </div>`;

            if (response.sources && response.sources.length > 0) {
                aiResponseHTML += '<div class="citation mt-3 pt-2 border-t border-gray-300">';
                aiResponseHTML += '<strong class="text-xs text-gray-600">Nguồn tham khảo (từ Google Search):</strong><ul class="text-xs list-disc pl-4">';
                response.sources.forEach(source => {
                    aiResponseHTML += `<li><a href="${source.uri}" target="_blank" rel="noopener noreferrer" class="text-blue-600 hover:underline">${escapeHTML(source.title)}</a></li>`;
                });
                aiResponseHTML += '</ul></div>';
            }
            
            aiResponseHTML += `</div></div>`;
            ethicsChatWindow.innerHTML += aiResponseHTML;
            ethicsChatWindow.scrollTop = ethicsChatWindow.scrollHeight;
        }
    }

    const irbChecklist = document.getElementById('irb-checklist');
    const checklistProgress = document.getElementById('checklist-progress');

    if (irbChecklist && checklistProgress) {
        const updateChecklist = () => {
            const boxes = irbChecklist.querySelectorAll('input[type="checkbox"]');
            const checked = irbChecklist.querySelectorAll('input[type="checkbox"]:checked').length;
            checklistProgress.textContent = `${checked}/${boxes.length} hoàn thành`;
        };

        irbChecklist.addEventListener('change', updateChecklist);
        updateChecklist();
    }

});