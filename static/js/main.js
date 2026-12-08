document.addEventListener('DOMContentLoaded', () => {
    const sidebar = document.getElementById('sidebar');
    const sidebarToggle = document.getElementById('sidebarToggle');
    const sidebarClose = document.getElementById('sidebarClose');
    const sidebarBackdrop = document.getElementById('sidebarBackdrop');

    const closeSidebar = () => {
        if (!sidebar) return;
        sidebar.classList.remove('open');
        if (sidebarBackdrop) sidebarBackdrop.classList.remove('visible');
        if (sidebarToggle) sidebarToggle.setAttribute('aria-expanded', 'false');
    };

    const openSidebar = () => {
        if (!sidebar) return;
        sidebar.classList.add('open');
        if (sidebarBackdrop) sidebarBackdrop.classList.add('visible');
        if (sidebarToggle) sidebarToggle.setAttribute('aria-expanded', 'true');
    };

    if (sidebarToggle) {
        sidebarToggle.addEventListener('click', () => {
            if (sidebar.classList.contains('open')) {
                closeSidebar();
            } else {
                openSidebar();
            }
        });
    }

    if (sidebarClose) {
        sidebarClose.addEventListener('click', closeSidebar);
    }

    if (sidebarBackdrop) {
        sidebarBackdrop.addEventListener('click', closeSidebar);
    }

    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') {
            closeSidebar();
        }
    });

    // Dashboard recent borrowing activity instant filter
    const searchInput = document.getElementById('activitySearch');
    const table = document.getElementById('recentLoansTable');
    const filterButtons = document.querySelectorAll('.pill-btn[data-filter]');

    if (table) {
        const rows = Array.from(table.querySelectorAll('tbody tr[data-status]'));
        let activeFilter = 'all';

        const applyFilters = () => {
            const query = (searchInput ? searchInput.value : '').trim().toLowerCase();

            rows.forEach((row) => {
                const rowStatus = row.getAttribute('data-status') || '';
                const rowText = row.textContent.toLowerCase();
                const matchesStatus =
                    activeFilter === 'all' ||
                    rowStatus === activeFilter ||
                    (activeFilter === 'borrowed' && rowStatus === 'overdue');
                const matchesQuery = !query || rowText.includes(query);

                row.style.display = matchesStatus && matchesQuery ? '' : 'none';
            });
        };

        if (searchInput) {
            searchInput.addEventListener('input', applyFilters);
        }

        filterButtons.forEach((btn) => {
            btn.addEventListener('click', () => {
                filterButtons.forEach((other) => other.classList.remove('active'));
                btn.classList.add('active');
                activeFilter = btn.getAttribute('data-filter') || 'all';
                applyFilters();
            });
        });
    }
});
