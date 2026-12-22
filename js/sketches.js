(() => {
  // Each sketch works as a still drawing; a function here adds its control.
  // Add one per <figure data-sketch="name">.
  const sketches = {
    curb(figure) {
      const control = figure.querySelector('.sk-control');
      const input = control.querySelector('input');
      const clock = control.querySelector('.sk-time');
      const HOUR = 60;
      // Minutes after midnight on a cleaning Tuesday. Start counts, end does not.
      // The sweeper drives with the traffic: west on the north side, east on the south.
      const sides = [
        { name: 'North', from: 11 * HOUR, to: 12.5 * HOUR, sweep: [604, 250] },
        { name: 'South', from: 9.5 * HOUR, to: 11 * HOUR, sweep: [60, 400] },
      ].map(side => ({
        ...side,
        group: figure.querySelector(`[data-side="${side.name.toLowerCase()}"]`),
        state: figure.querySelector(`[data-state="${side.name.toLowerCase()}"]`),
      }));

      const format = (minutes, full) => {
        const hour = Math.floor(minutes / HOUR);
        const rest = minutes % HOUR;
        const tail = rest || full ? `:${String(rest).padStart(2, '0')}` : '';
        return `${hour % 12 || 12}${tail} ${hour < 12 ? 'AM' : 'PM'}`;
      };

      const draw = () => {
        const now = Number(input.value);
        const spoken = sides.map(({ name, from, to, sweep, group, state }) => {
          const closed = now >= from && now < to;
          const label = closed ? `No parking until ${format(to)}`
            : now < from ? `OK until ${format(from)}`
            : `OK until Friday, ${format(from)}`;
          const progress = Math.min(1, Math.max(0, (now - from) / (to - from)));
          group.classList.toggle('is-closed', closed);
          state.classList.toggle('is-closed', closed);
          group.querySelector('.sk-sweeper').style.transform =
            `translateX(${Math.round(sweep[0] + (sweep[1] - sweep[0]) * progress)}px)`;
          state.textContent = label;
          return `${name} side: ${label}.`;
        });
        clock.textContent = format(now, true);
        input.setAttribute('aria-valuetext', `${format(now, true)}. ${spoken.join(' ')}`);
      };

      input.addEventListener('input', draw);
      draw();
      control.hidden = false;
    },

    sync(figure) {
      const control = figure.querySelector('.sk-control');
      const button = control.querySelector('.sk-step');
      const status = control.querySelector('.sk-status');
      const after = control.querySelector('[value="after"]');
      // Which phones show set 3 ticked, and whether a sync is running.
      const steps = [
        { next: 'Start a sync', say: 'Sets 1 and 2 are ticked on both phones.' },
        { next: 'Tick set 3', live: true, say: 'A sync is running.' },
        { next: 'Let it finish', live: true, yours: true, say: 'You ticked set 3 while the sync was still running.' },
        { next: 'Un-tick set 3', yours: true, other: true, say: 'The sync finished. Set 3 is ticked on both phones.' },
        { next: 'Sync again', other: true, say: 'You un-ticked set 3. Your other phone still shows it ticked.' },
      ];
      const before = {
        next: 'Start over', yours: true, other: true, back: true,
        say: 'Set 3 is back on both phones. The server called it new, so the phone dropped the deletion.',
      };
      const fixed = { next: 'Start over', say: 'Set 3 stays deleted on both phones.' };
      let step = 0;

      const show = (selector, on) => {
        for (const part of figure.querySelectorAll(selector)) part.classList.toggle('sk-off', !on);
      };
      const draw = () => {
        const now = steps[step] || (after.checked ? fixed : before);
        show('[data-set3="yours"]', now.yours);
        show('[data-set3="other"]', now.other);
        show('.sk-back', now.back);
        show('.sk-live', now.live);
        show('.sk-idle', !now.live);
        button.textContent = now.next;
        if (status.textContent !== now.say) status.textContent = now.say;
      };

      button.addEventListener('click', () => {
        step = (step + 1) % (steps.length + 1);
        draw();
      });
      control.addEventListener('change', draw);
      draw();
      control.hidden = false;
    },

    week(figure) {
      const [streakOut, strengthOut] = figure.querySelectorAll('[data-out]');
      const fill = figure.querySelector('.sk-fill');
      const status = figure.querySelector('.sk-status');
      const boxes = figure.querySelectorAll('.sk-day');
      const buttons = [...figure.querySelectorAll('.sk-days button')];
      const names = buttons.map(button => button.getAttribute('aria-label').split(',')[0]);
      const week = ['kept', 'kept', 'kept', 'missed', 'kept', 'kept', 'kept'];
      const next = { missed: 'rest', rest: 'kept', kept: 'missed' };
      const BEFORE = 23; // Kept days leading up to this week.
      const MAX_REST = 2;
      const DECAY = 0.5 ** (1 / 15); // A miss costs strength; 15 in a row halve it.

      const draw = (note = '') => {
        let streak = BEFORE;
        let strength = 1 - DECAY ** BEFORE;
        week.forEach((state, day) => {
          if (state === 'kept') streak += 1;
          if (state === 'missed') streak = 0;
          if (state !== 'rest') strength = strength * DECAY + (state === 'kept' ? 1 - DECAY : 0);
          boxes[day].setAttribute('class', `sk-day is-${state}`);
          buttons[day].setAttribute('aria-label', `${names[day]}, ${state}`);
        });
        const score = Math.round(strength * 100);
        streakOut.textContent = streak;
        strengthOut.textContent = score;
        fill.style.strokeDashoffset = 100 - score;
        status.classList.toggle('is-note', Boolean(note));
        status.textContent = `${note}Streak ${streak}, strength ${score}.`;
      };

      buttons.forEach((button, day) => button.addEventListener('click', () => {
        const full = week[day] === 'missed' && week.filter(state => state === 'rest').length >= MAX_REST;
        week[day] = full ? 'kept' : next[week[day]];
        draw(full ? 'Two rest days is the limit in any seven. ' : '');
      }));
      draw();
      for (const part of figure.querySelectorAll('[hidden]')) part.removeAttribute('hidden');
    },
  };

  for (const figure of document.querySelectorAll('[data-sketch]')) {
    sketches[figure.dataset.sketch]?.(figure);
  }
})();
