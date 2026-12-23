'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { DatabaseSync } = require('node:sqlite');

const root = path.resolve(__dirname, '..');
const databasePath = path.join(root, 'data.db');
const outputPath = path.join(root, 'published-projects-fallback.json');

function main() {
  if (!fs.existsSync(databasePath)) throw new Error('data.db is required to export published projects');

  const database = new DatabaseSync(databasePath, { readOnly: true });
  try {
    const columns = new Set(database.prepare('pragma table_info(projects)').all().map(column => column.name));
    const featured = columns.has('featured') ? 'featured' : '1 as featured';
    const sort = columns.has('sort') ? 'sort' : '0 as sort';
    const postersPath = path.join(root, 'public', 'demo', 'media-posters', 'manifest.json');
    const posters = JSON.parse(fs.readFileSync(postersPath, 'utf8')).posters;
    const rows = database.prepare(`
      select id,slug,title,category,summary,${featured},${sort}
      from projects where published=1 order by id
    `).all();
    const projects = rows.filter(project =>
      typeof project.slug === 'string' &&
      /^[\w-]+$/.test(project.slug) &&
      typeof project.title === 'string' &&
      fs.existsSync(path.join(root, 'app', 'demo', 'content', `${project.slug === 'velluto-soft-serve' ? 'velluto' : project.slug}.json`))
    ).map(project => {
      const prefixes = [
        `${project.slug}/media/hero.mp4`,
        `${project.slug}/assets/hero.mp4`,
        `${project.slug}/assets/trimurti-web.mp4`,
      ];
      const video = prefixes.find(source => posters[source]) ||
        Object.keys(posters).find(source => source.startsWith(`${project.slug}/media/inline-`));
      return { ...project, cover_url: video ? posters[video] : null };
    });
    fs.writeFileSync(outputPath, `${JSON.stringify(projects, null, 2)}\n`);
    console.log(`Exported ${projects.length} published projects with static demo previews.`);
  } finally {
    database.close();
  }
}

try {
  main();
} catch (error) {
  console.error('Could not export published project fallback:', error.message);
  process.exitCode = 1;
}
