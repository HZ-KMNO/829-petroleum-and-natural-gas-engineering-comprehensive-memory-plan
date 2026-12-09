import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { AppShell } from './AppShell';

const renderShell = () => renderToStaticMarkup(
  <AppShell
    activeView="cloze"
    onChangeView={() => {}}
    stats={{ total: 369, started: 0, mastered: 0, mistakes: 0, percent: 0 }}
    profile={{ username: '测试玩家', avatar: 'book' }}
    onSwitchProfile={() => {}}
  >
    <section>挖空册内容</section>
  </AppShell>,
);

describe('app shell navigation', () => {
  it('offers the cloze book as a first-class destination', () => {
    const markup = renderShell();

    expect(markup).toContain('挖空册');
    expect(markup).toContain('挖空册内容');
    expect(markup).toContain('primary-nav');
  });

  it('keeps the cloze book in the mobile bottom navigation', () => {
    const markup = renderShell();
    const bottomNav = markup.slice(markup.indexOf('bottom-nav'));

    expect(bottomNav).toContain('挖空册');
  });

  it('offers objective practice from both navigation bars', () => {
    const markup = renderShell();
    const bottomNav = markup.slice(markup.indexOf('bottom-nav'));

    expect(markup.slice(0, markup.indexOf('bottom-nav'))).toContain('刷题');
    expect(bottomNav).toContain('刷题');
  });
});
