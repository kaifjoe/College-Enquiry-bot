document.addEventListener('DOMContentLoaded', () => {
    const chatForm = document.getElementById('chatForm');
    const chatInput = document.getElementById('chatInput');
    const chatWindow = document.getElementById('chatWindow');

    function appendMessage(sender, text) {
        if (!chatWindow) {
            return;
        }

        const wrapper = document.createElement('div');
        wrapper.className = `message ${sender}`;
        wrapper.innerHTML = `<strong>${sender === 'user' ? 'You' : 'Assistant'}</strong><p></p>`;
        wrapper.querySelector('p').textContent = text;
        chatWindow.appendChild(wrapper);
        chatWindow.scrollTop = chatWindow.scrollHeight;
    }

    if (document.querySelectorAll('.topic-chip').length > 0) {
        document.querySelectorAll('.topic-chip').forEach((button) => {
            button.addEventListener('click', () => {
                if (chatInput) {
                    chatInput.value = button.dataset.question || button.textContent.trim();
                    chatInput.focus();
                }
            });
        });
    }

    if (!chatForm) {
        return;
    }

    chatForm.addEventListener('submit', async (event) => {
        event.preventDefault();

        const question = chatInput.value.trim();
        if (!question) {
            return;
        }

        appendMessage('user', question);
        chatInput.value = '';

        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ question }),
            });

            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || 'Unable to get a response.');
            }

            appendMessage('bot', data.answer);
        } catch (error) {
            appendMessage('bot', error.message);
        }
    });
});
