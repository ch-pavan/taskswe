import {parse} from '@datasert/cronjs-parser';
import {getFutureMatches, isTimeMatches} from '@datasert/cronjs-matcher';

describe('example', () => {
  it('finds the next times', () => {
    expect(getFutureMatches('0 13 * * ?', {startAt: '2026-01-01T00:00:00Z', matchCount: 2})).toEqual([
      '2026-01-01T13:00:00Z',
      '2026-01-02T13:00:00Z',
    ]);
  });

  it('takes a parsed expression too', () => {
    expect(isTimeMatches(parse('0 13 * * ?'), '2026-01-01T13:00:00Z')).toBe(true);
  });
});
