/** Local deep links for a match ID (ports match Desk process registry). */

export type MatchLink = {
  id: string;
  title: string;
  url: string;
  hint?: string;
};

export function buildMatchLinks(matchId: string): MatchLink[] {
  const id = encodeURIComponent(matchId.trim());
  if (!matchId.trim()) return [];
  return [
    {
      id: 'overlay',
      title: 'Overlay (OBS)',
      url: `http://127.0.0.1:5173/overlay/${id}`,
    },
    {
      id: 'director',
      title: 'Режиссёр',
      url: `http://127.0.0.1:5174/director/${id}`,
    },
    {
      id: 'overlay-lab',
      title: 'Лаборатория оверлея',
      url: `http://127.0.0.1:5173/overlay-lab?match=${id}`,
    },
    {
      id: 'judge',
      title: 'Судья',
      url: 'http://127.0.0.1:5175/',
      hint: 'Invite — «Получить ссылки команды»',
    },
  ];
}

export function openAllMatchTabs(matchId: string): void {
  const links = buildMatchLinks(matchId).filter((l) => l.id !== 'judge');
  for (const link of links) {
    window.open(link.url, '_blank', 'noopener,noreferrer');
  }
}
