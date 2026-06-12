// Shared frontend helpers for JOL Energy BI Dashboard

(function(){
  function getCtx(id){
    const el = document.getElementById(id);
    if(!el) throw new Error(`Chart canvas not found: ${id}`);
    return el.getContext('2d');
  }

  // Generic label-color mapping for chart consistency
  function withDefaultColors(labelsLength, colors){
    const palette = colors && colors.length ? colors : [
      '#3b82f6','#06b6d4','#10b981','#f59e0b','#ef4444',
      '#8b5cf6','#a78bfa','#c084fc','#e879f9','#f43f5e','#14b8a6','#f97316'
    ];
    return Array.from({length: labelsLength}, (_,i)=>palette[i%palette.length]);
  }

  window.makeBarChart = function(canvasId, labels, values, colors){
    const ctx = getCtx(canvasId);
    const bg = withDefaultColors(labels.length, colors);
    return new Chart(ctx, {
      type:'bar',
      data:{
        labels,
        datasets:[{label:'Count', data:values, backgroundColor:bg, borderWidth:0}]
      },
      options:{
        responsive:true,
        maintainAspectRatio:false,
        plugins:{legend:{display:false}},
        scales:{
          y:{beginAtZero:true}
        }
      }
    });
  }

  window.makeHorizontalBarChart = function(canvasId, labels, values, colors){
    const ctx = getCtx(canvasId);
    const bg = withDefaultColors(labels.length, colors);
    return new Chart(ctx, {
      type:'bar',
      data:{
        labels,
        datasets:[{label:'Count', data:values, backgroundColor:bg, borderWidth:0}]
      },
      options:{
        responsive:true,
        maintainAspectRatio:false,
        indexAxis:'y',
        plugins:{legend:{display:false}},
        scales:{
          x:{beginAtZero:true}
        }
      }
    });
  }

  window.makeDoughnutChart = function(canvasId, labels, values, colors){
    const ctx = getCtx(canvasId);
    const bg = withDefaultColors(labels.length, colors);
    return new Chart(ctx, {
      type:'doughnut',
      data:{
        labels,
        datasets:[{data:values, backgroundColor:bg, borderWidth:0}]
      },
      options:{
        responsive:true,
        maintainAspectRatio:false,
        plugins:{legend:{position:'bottom', labels:{boxWidth:12}}}
      }
    });
  }

  window.makeLineChart = function(canvasId, labels, values, color, yLabel){
    const ctx = getCtx(canvasId);
    return new Chart(ctx, {
      type:'line',
      data:{
        labels,
        datasets:[{
          label: yLabel || 'Value',
          data: values,
          borderColor: color || '#3b82f6',
          backgroundColor: (color || '#3b82f6') + '22',
          fill: false,
          tension: 0.35,
          pointRadius: 3
        }]
      },
      options:{
        responsive:true,
        maintainAspectRatio:false,
        plugins:{legend:{display:true}},
        scales:{
          y:{beginAtZero:false}
        }
      }
    });
  }

  window.buildPagination = function({
    currentPage,
    totalPages,
    containerId,
    totalRecords = null,
    perPage = null
  }){
    const container = document.getElementById(containerId);
    if(!container) return '';

    if(totalPages <= 1){
      if(totalRecords !== null){
        const showingTo = totalRecords ? Math.min(totalRecords, currentPage * (perPage || totalRecords)) : null;
        return `<div class="pagination-summary text-muted small">Showing 1-${showingTo || totalRecords} of ${totalRecords}</div>`;
      }
      return '';
    }

    // If buildPagination is called with wrong signature, keep pagination visible safely
    if(typeof containerId === 'undefined' || containerId === null){
      // nothing
    }

    const safePerPage = perPage || (totalRecords ? Math.ceil(totalRecords/totalPages) : null);
    const showingFrom = totalRecords !== null && safePerPage ? (currentPage-1)*safePerPage + 1 : null;
    const showingTo = totalRecords !== null && safePerPage ? Math.min(totalRecords, currentPage*safePerPage) : null;

    let html = '';
    html += `<div class="d-flex align-items-center gap-2 flex-wrap pagination-bar">`;

    if(totalRecords !== null){
      html += `<div class="pagination-summary text-muted small">Showing ${showingFrom}-${showingTo} of ${totalRecords} suppliers</div>`;
    }

    html += `<div class="btn-group btn-group-sm" role="group" aria-label="Pagination">`;
    html += `<button class="btn btn-outline-secondary" ${currentPage<=1?'disabled':''} onclick="window.changePage && window.changePage(${currentPage-1})">Prev</button>`;

    const start = Math.max(1, currentPage-1);
    const end = Math.min(totalPages, currentPage+1);

    for(let p=start;p<=end;p++){
      html += `<button class="btn ${p===currentPage?'btn-primary':'btn-outline-secondary'}" onclick="window.changePage && window.changePage(${p})">${p}</button>`;
    }

    html += `<button class="btn btn-outline-secondary" ${currentPage>=totalPages?'disabled':''} onclick="window.changePage && window.changePage(${currentPage+1})">Next</button>`;
    html += `</div>`;

    html += `</div>`;
    return html;
  }


  // Sidebar toggle + theme toggle
  document.addEventListener('DOMContentLoaded', () => {
    // Generic toast helper
    window.toast = function(message, type){
      type = type || 'info';
      const color = type==='success'?'#22c55e': type==='error'?'#ef4444': type==='warning'?'#f59e0b':'#3b82f6';
      const toast = document.createElement('div');
      toast.className = 'bb-toast';
      toast.style.position = 'fixed';
      toast.style.right = '16px';
      toast.style.bottom = '16px';
      toast.style.zIndex = '2000';
      toast.style.padding = '12px 14px';
      toast.style.borderRadius = '14px';
      toast.style.border = '1px solid var(--border)';
      toast.style.background = 'rgba(255,255,255,.08)';
      toast.style.backdropFilter = 'blur(10px)';
      toast.style.color = 'var(--text)';
      toast.style.boxShadow = 'var(--shadow-2)';
      toast.style.maxWidth = '420px';
      toast.innerHTML = `<div style="display:flex;gap:10px;align-items:flex-start">
          <div style="margin-top:2px;color:${color}">●</div>
          <div style="font-size:13px;line-height:1.3">${message}</div>
        </div>`;
      document.body.appendChild(toast);
      setTimeout(()=>{
        toast.style.transition = 'opacity .25s ease';
        toast.style.opacity = '0';
        setTimeout(()=>toast.remove(), 260);
      }, 3200);
    };

    const sidebar = document.getElementById('sidebar');
    const sidebarToggle = document.getElementById('sidebarToggle');
    if(sidebarToggle && sidebar){
      sidebarToggle.addEventListener('click', () => {
        // Toggle using both states so CSS can reliably hide/show sidebar
        const isOpen = sidebar.classList.contains('open');
        if(isOpen){
          sidebar.classList.remove('open');
          sidebar.classList.add('closed');
        }else{
          sidebar.classList.remove('closed');
          sidebar.classList.add('open');
        }
      });
    }

    const themeToggle = document.getElementById('themeToggle');
    const themeIcon = document.getElementById('themeIcon');

    const themeToggleTop = document.getElementById('themeToggleTop');
    const themeIconTop = document.getElementById('themeIconTop');

    // Theme persistence
    const root = document.documentElement;
    const storedTheme = localStorage.getItem('jol_theme');
    if(storedTheme === 'light' || storedTheme === 'dark'){
      root.setAttribute('data-theme', storedTheme);
      if(themeIcon){
        themeIcon.className = storedTheme === 'light' ? 'bi bi-moon-stars-fill' : 'bi bi-sun-fill';
      }
      if(themeIconTop){
        themeIconTop.className = storedTheme === 'light' ? 'bi bi-moon-stars-fill' : 'bi bi-sun-fill';
      }
    }

    function bindThemeToggle(toggleEl, iconEl){
      if(!toggleEl) return;
      toggleEl.addEventListener('click', () => {
        const current = root.getAttribute('data-theme') || 'light';
        const next = current === 'light' ? 'dark' : 'light';
        root.setAttribute('data-theme', next);
        localStorage.setItem('jol_theme', next);
        if(iconEl){
          iconEl.className = next === 'light' ? 'bi bi-moon-stars-fill' : 'bi bi-sun-fill';
        }
      });
    }

    bindThemeToggle(themeToggle, themeIcon);
    bindThemeToggle(themeToggleTop, themeIconTop);


    // Basic refresh time display
    const refreshTime = document.getElementById('refreshTime');
    if(refreshTime){
      const tick = () => refreshTime.textContent = `Updated: ${new Date().toLocaleTimeString()}`;
      tick();
      setInterval(tick, 30000);
    }
  });
})();

