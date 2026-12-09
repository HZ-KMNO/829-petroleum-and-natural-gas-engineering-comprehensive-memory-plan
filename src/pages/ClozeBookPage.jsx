import { Eye, EyeOff, Image as ImageIcon, Search } from 'lucide-react';
import { memo, useCallback, useDeferredValue, useEffect, useMemo, useRef, useState } from 'react';
import { splitParagraph } from '../components/QuestionContent';
import { questionTypeLabel } from '../questionTypes';
import {
  blankKeyMap,
  chapterLabel,
  chapterOptions,
  clozeKey,
  countQuestionBlanks,
  countRevealed,
  filterClozeQuestions,
  imageIndexMap,
  questionBlankKeys,
  sanitizeClozeBook,
} from '../clozeBook';

function ClozeBlank({ text, clozeType, revealed, onToggle }) {
  return (
    <button
      type="button"
      className={`answer-blank is-interactive cloze-blank${revealed ? ' is-revealed' : ''}${clozeType === 'mnemonic' ? ' answer-blank-mnemonic' : ''}`}
      data-cloze-type={clozeType}
      aria-label={revealed ? '隐藏此处答案' : '显示此处答案'}
      aria-pressed={revealed}
      onClick={onToggle}
    >
      <span className="answer-blank-sizer">{text}</span>
    </button>
  );
}

const ClozeCard = memo(function ClozeCard({
  question,
  revealedKeys,
  revealedImages,
  onToggleBlank,
  onRevealImage,
  onSetQuestion,
}) {
  const revealedSet = useMemo(() => new Set(revealedKeys ?? []), [revealedKeys]);
  const imageSet = useMemo(() => new Set(revealedImages ?? []), [revealedImages]);
  const blankKeys = useMemo(() => questionBlankKeys(question), [question]);
  const total = blankKeys.length;
  const shown = revealedKeys?.length ?? 0;
  const done = total > 0 && shown >= total;
  const chapterText = chapterLabel(question.chapter);

  return (
    <article className="cloze-card" id={`cloze-q${question.id}`}>
      <header className="cloze-card-head">
        <span className="cloze-card-number">第 {question.id} 题</span>
        <span className="cloze-card-type">{questionTypeLabel(question.category)}</span>
        <span className="cloze-card-chapter">{chapterText}</span>
        <span className={`cloze-card-count${done ? ' is-done' : ''}`}>{shown} / {total}</span>
        <button
          type="button"
          className="cloze-card-toggle"
          onClick={() => onSetQuestion(question.id, blankKeys, !done)}
          aria-pressed={done}
        >
          {done ? '收起本题' : '显示本题'}
        </button>
      </header>
      <div className="cloze-card-body">
        {(question.blocks ?? []).map((block, blockIndex) => {
          if (block.type === 'paragraph') {
            const parts = splitParagraph(block.text ?? '', block.clozes ?? []);
            return (
              <p key={blockIndex}>
                {parts.map((part, partIndex) => (
                  part.kind === 'fill' ? (
                    <ClozeBlank
                      key={partIndex}
                      text={part.text}
                      clozeType={part.clozeType}
                      revealed={revealedSet.has(clozeKey(blockIndex, part.clozeIndex))}
                      onToggle={() => onToggleBlank(question.id, clozeKey(blockIndex, part.clozeIndex))}
                    />
                  ) : part.text
                ))}
              </p>
            );
          }
          if (block.type === 'spacer') return <div className="content-spacer" key={blockIndex} />;
          if (block.type === 'separator') return <div className="content-separator" key={blockIndex} />;
          if (block.type === 'image') {
            return imageSet.has(blockIndex) ? (
              <img
                className="question-image"
                src={block.src}
                alt={`第 ${question.id} 题公式或示意图`}
                key={blockIndex}
              />
            ) : (
              <button
                className="question-image-blank"
                type="button"
                onClick={() => onRevealImage(question.id, blockIndex)}
                aria-label="显示公式图片"
                title="显示公式图片"
                key={blockIndex}
              >
                <ImageIcon size={24} />
              </button>
            );
          }
          return null;
        })}
      </div>
    </article>
  );
});

export function ClozeBookPage({
  questions,
  clozeBook,
  onChangeClozeBook,
  initialSearch = '',
  initialChapter = 'all',
  onViewStateChange,
}) {
  // The saved record is sanitized once at mount so an edited question bank can
  // never leave counters pointing at clozes or images that no longer exist.
  const initialReveals = useMemo(() => sanitizeClozeBook(clozeBook, questions), []);
  const [revealedBlanks, setRevealedBlanks] = useState(initialReveals.blanks);
  const [revealedImages, setRevealedImages] = useState(initialReveals.images);
  const [search, setSearch] = useState(initialSearch);
  const [chapter, setChapter] = useState(initialChapter);
  const deferredSearch = useDeferredValue(search);

  const updateSearch = (value) => {
    setSearch(value);
    onViewStateChange?.({ search: value });
  };
  const updateChapter = (value) => {
    setChapter(value);
    onViewStateChange?.({ chapter: value });
  };

  // The reveal state is mirrored in refs so a click updates the card immediately;
  // each change is written back to the player save without waiting for a re-render.
  const blanksRef = useRef(revealedBlanks);
  const imagesRef = useRef(revealedImages);
  const persistRef = useRef(onChangeClozeBook);

  useEffect(() => {
    persistRef.current = onChangeClozeBook;
  }, [onChangeClozeBook]);

  const persist = useCallback((blanks, images) => {
    persistRef.current?.({ blanks, images });
  }, []);

  const toggleBlank = useCallback((questionId, key) => {
    const current = blanksRef.current[questionId] ?? [];
    const nextForQuestion = current.includes(key)
      ? current.filter((item) => item !== key)
      : [...current, key];
    const next = { ...blanksRef.current };
    if (nextForQuestion.length) next[questionId] = nextForQuestion;
    else delete next[questionId];
    blanksRef.current = next;
    setRevealedBlanks(next);
    persist(next, imagesRef.current);
  }, [persist]);

  const revealImage = useCallback((questionId, blockIndex) => {
    const current = imagesRef.current[questionId] ?? [];
    if (current.includes(blockIndex)) return;
    const next = { ...imagesRef.current, [questionId]: [...current, blockIndex] };
    imagesRef.current = next;
    setRevealedImages(next);
    persist(blanksRef.current, next);
  }, [persist]);

  const setQuestionBlanks = useCallback((questionId, keys, reveal) => {
    const next = { ...blanksRef.current };
    if (reveal) next[questionId] = [...keys];
    else delete next[questionId];
    blanksRef.current = next;
    setRevealedBlanks(next);
    persist(next, imagesRef.current);
  }, [persist]);

  const allBlankKeys = useMemo(() => blankKeyMap(questions), [questions]);
  const allImageIndexes = useMemo(() => imageIndexMap(questions), [questions]);

  const showAll = useCallback(() => {
    const nextBlanks = { ...allBlankKeys };
    const nextImages = { ...allImageIndexes };
    blanksRef.current = nextBlanks;
    imagesRef.current = nextImages;
    setRevealedBlanks(nextBlanks);
    setRevealedImages(nextImages);
    persist(nextBlanks, nextImages);
  }, [allBlankKeys, allImageIndexes, persist]);

  const hideAll = useCallback(() => {
    blanksRef.current = {};
    imagesRef.current = {};
    setRevealedBlanks({});
    setRevealedImages({});
    persist({}, {});
  }, [persist]);

  const filteredQuestions = useMemo(
    () => filterClozeQuestions(questions, { search: deferredSearch, chapter }),
    [chapter, deferredSearch, questions],
  );
  const chapters = useMemo(() => chapterOptions(questions), [questions]);
  const totalBlanks = useMemo(
    () => questions.reduce((total, question) => total + countQuestionBlanks(question), 0),
    [questions],
  );
  const revealedCount = useMemo(() => countRevealed(revealedBlanks), [revealedBlanks]);
  const percent = totalBlanks ? Math.round((revealedCount / totalBlanks) * 100) : 0;

  return (
    <section className="page cloze-book-page">
      <header className="page-header">
        <div>
          <p className="date-label">完整题库 · 逐空揭示</p>
          <h1>挖空册</h1>
        </div>
        <div className="result-count">
          <strong>{revealedCount}</strong>
          <span>/ {totalBlanks} 空已揭示</span>
        </div>
      </header>

      <div className="cloze-progress" aria-hidden="true">
        <span style={{ width: `${percent}%` }} />
      </div>

      <div className="library-controls">
        <label className="search-field">
          <Search size={19} />
          <input
            value={search}
            onChange={(event) => updateSearch(event.target.value)}
            placeholder="搜索题目或答案关键词"
            aria-label="搜索题目或答案关键词"
          />
        </label>
        <div className="library-filter-group">
          <label className="category-filter">
            <span>章节</span>
            <select value={chapter} onChange={(event) => updateChapter(event.target.value)} aria-label="按章节筛选">
              <option value="all">全部章节</option>
              {chapters.map(({ number, label, title }) => (
                <option value={number} key={number}>{label} {title}</option>
              ))}
            </select>
          </label>
          <div className="filter-tabs cloze-actions">
            <button type="button" onClick={showAll}><Eye size={16} />全部显示</button>
            <button type="button" onClick={hideAll}><EyeOff size={16} />全部隐藏</button>
          </div>
        </div>
      </div>

      <p className="cloze-summary">
        显示 {filteredQuestions.length} / {questions.length} 题 · 已揭示 {revealedCount} / {totalBlanks} 空
      </p>

      <div className="cloze-list">
        {filteredQuestions.map((question) => (
          <ClozeCard
            key={question.id}
            question={question}
            revealedKeys={revealedBlanks[question.id]}
            revealedImages={revealedImages[question.id]}
            onToggleBlank={toggleBlank}
            onRevealImage={revealImage}
            onSetQuestion={setQuestionBlanks}
          />
        ))}
        {filteredQuestions.length === 0 && (
          <div className="empty-state"><Search size={28} /><p>没有找到符合条件的题目</p></div>
        )}
      </div>

      <p className="cloze-note">
        点击横线逐空显示答案，再点一次重新遮住；点击虚线框显示公式图片。
        「显示本题」只看这一题，「全部显示 / 全部隐藏」可快速过一遍；揭示记录按玩家保存在本机存档里。
      </p>
    </section>
  );
}
