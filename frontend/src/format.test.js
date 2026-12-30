import { decimal, metres } from './format';

test('values are written as in the tables of the article', () => {
  expect(decimal(446.41)).toBe('446.4');
  expect(decimal(7.287)).toBe('7.29');
  expect(decimal(0.1944)).toBe('0.194');
  expect(decimal(0.0097)).toBe('0.00970');
  expect(decimal(null)).toBe('—');
  expect(metres(725.4)).toBe('725');
  expect(metres(undefined)).toBe('—');
});
