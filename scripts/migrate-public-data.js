'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { DatabaseSync } = require('node:sqlite');
const { Pool } = require('pg');
const { S3Client, HeadObjectCommand, PutObjectCommand } = require('@aws-sdk/client-s3');

const ROOT = path.resolve(__dirname, '..');
const uploadsDir = path.join(ROOT, 'uploads');
const required = ['DATABASE_URL', 'AWS_ENDPOINT_URL_S3', 'AWS_REGION', 'AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY', 'MEDIA_BUCKET', 'MEDIA_PUBLIC_URL'];
const missing = required.filter(key => !process.env[key]);
if (missing.length) {
  console.error(`Set these environment variables before migrating: ${missing.join(', ')}`);
  process.exit(1);
}

const contentTypes = {
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
  '.webp': 'image/webp',
  '.gif': 'image/gif',
  '.mp4': 'video/mp4',
  '.webm': 'video/webm',
  '.mov': 'video/quicktime',
};

async function main() {
  const source = new DatabaseSync(path.join(ROOT, 'data.db'), { readOnly: true });
  const pool = new Pool({ connectionString: process.env.DATABASE_URL, max: 2 });
  const storage = new S3Client({
    region: process.env.AWS_REGION,
    endpoint: process.env.AWS_ENDPOINT_URL_S3,
    forcePathStyle: true,
    requestChecksumCalculation: 'WHEN_REQUIRED',
    credentials: {
      accessKeyId: process.env.AWS_ACCESS_KEY_ID,
      secretAccessKey: process.env.AWS_SECRET_ACCESS_KEY,
    },
  });

  try {
    const columns = new Set(source.prepare('pragma table_info(projects)').all().map(row => row.name));
    const featuredField = columns.has('featured') ? 'featured' : '1 as featured';
    const sortField = columns.has('sort') ? 'sort' : '0 as sort';
    const projects = source.prepare(`
      select id,slug,title,category,summary,description,live_url,${featuredField},${sortField},created_at
      from projects where published=1 order by id
    `).all();
    const projectById = new Map(projects.map(project => [project.id, project]));
    const mediaByProject = new Map();
    const mediaRows = source.prepare('select project_id,kind,file,pos from media order by project_id,pos,id').all();

    for (const media of mediaRows) {
      if (!/^[a-f0-9]{24}\.[a-z0-9]+$/i.test(media.file)) {
        throw new Error(`Unexpected media filename in the local database: ${media.file}`);
      }
      const owner = projectById.get(media.project_id);
      if (!owner) continue;
      const localPath = path.resolve(uploadsDir, media.file);
      if (!localPath.startsWith(uploadsDir + path.sep) || !fs.existsSync(localPath) || !fs.statSync(localPath).isFile()) {
        throw new Error(`Referenced local media file is missing: ${media.file}`);
      }
      const items = mediaByProject.get(owner.id) || [];
      items.push({ ...media, localPath });
      mediaByProject.set(owner.id, items);
    }

    await pool.query('select id from projects limit 0');
    let copiedProjects = 0;
    let copiedMedia = 0;

    for (const project of projects) {
      await pool.query(`
        insert into projects(slug,title,category,summary,description,live_url,published,featured,sort,created_at)
        values($1,$2,$3,$4,$5,$6,1,$7,$8,$9)
        on conflict(slug) do update set
          title=excluded.title,category=excluded.category,summary=excluded.summary,
          description=excluded.description,live_url=excluded.live_url,published=1,
          featured=excluded.featured,sort=excluded.sort
      `, [project.slug, project.title, project.category, project.summary, project.description, project.live_url, project.featured, project.sort, project.created_at]);
      const { rows: [cloudProject] } = await pool.query('select id from projects where slug=$1', [project.slug]);
      copiedProjects++;

      for (const media of mediaByProject.get(project.id) || []) {
        const key = media.file;
        try {
          await storage.send(new HeadObjectCommand({ Bucket: process.env.MEDIA_BUCKET, Key: key }));
        } catch (error) {
          if (error.$metadata?.httpStatusCode !== 404 && error.name !== 'NotFound' && error.name !== 'NoSuchKey') throw error;
          const extension = path.extname(key).toLowerCase();
          const contentType = contentTypes[extension];
          if (!contentType) throw new Error(`Unsupported media type for ${key}`);
          await storage.send(new PutObjectCommand({
            Bucket: process.env.MEDIA_BUCKET,
            Key: key,
            Body: fs.createReadStream(media.localPath),
            ContentLength: fs.statSync(media.localPath).size,
            ContentType: contentType,
          }));
        }

        const { rows } = await pool.query(
          'select id from media where project_id=$1 and file=$2',
          [cloudProject.id, key],
        );
        if (!rows.length) {
          await pool.query(
            'insert into media(project_id,kind,file,pos) values($1,$2,$3,$4)',
            [cloudProject.id, media.kind, key, media.pos],
          );
          copiedMedia++;
        }
      }
    }

    console.log(`Migrated ${copiedProjects} published projects and ${copiedMedia} media records.`);
    console.log('User accounts, subscriptions, enquiries, source code, and prompts were not migrated.');
  } finally {
    source.close();
    storage.destroy();
    await pool.end();
  }
}

main().catch(error => {
  console.error('Public data migration failed:', error);
  process.exitCode = 1;
});
