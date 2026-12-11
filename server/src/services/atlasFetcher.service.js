import { MongoClient } from "mongodb";

const SYSTEM_DATABASES = new Set(["admin", "local", "config"]);

/**
 * Extract an explicit database name from a MongoDB Atlas URI path, if provided.
 * Returns null when the URI has no database path (e.g., mongodb+srv://u:p@cluster.mongodb.net/).
 */
export function parseDatabaseFromUri(uri) {
  try {
    const normalized = uri.replace(/^mongodb(\+srv)?:\/\//i, "http://");
    const parsed = new URL(normalized);
    const dbName = parsed.pathname.replace(/^\/+/, "").split("/")[0].trim();
    return dbName || null;
  } catch {
    return null;
  }
}

/**
 * Recursively convert BSON values (ObjectId, Date, Decimal128, Long, Binary) into
 * clean JSON-safe values.
 */
export function serializeBsonValue(value) {
  if (value === null || value === undefined) {
    return null;
  }
  if (value instanceof Date) {
    return value.toISOString();
  }
  if (Array.isArray(value)) {
    return value.map(serializeBsonValue);
  }
  if (typeof value === "object") {
    if (value._bsontype === "ObjectId" || value._bsontype === "ObjectID") {
      return value.toString();
    }
    if (value._bsontype === "Decimal128" || value._bsontype === "Long") {
      return Number.isFinite(Number(value.toString())) ? Number(value.toString()) : value.toString();
    }
    if (value._bsontype === "Binary" || Buffer.isBuffer(value)) {
      return `<Binary:${value.length ?? value.buffer?.length ?? 0}bytes>`;
    }
    if (typeof value.toHexString === "function") {
      return value.toHexString();
    }
    const result = {};
    for (const [k, v] of Object.entries(value)) {
      result[k] = serializeBsonValue(v);
    }
    return result;
  }
  return value;
}

/**
 * Infer field names and observed types across a collection's fetched documents.
 */
export function inferFieldTypes(docs) {
  const fieldMap = new Map();

  for (const doc of docs) {
    if (!doc || typeof doc !== "object") continue;
    for (const [key, val] of Object.entries(doc)) {
      if (!fieldMap.has(key)) {
        fieldMap.set(key, new Set());
      }
      const types = fieldMap.get(key);
      if (val === null || val === undefined) {
        types.add("null");
      } else if (Array.isArray(val)) {
        types.add("array");
      } else if (typeof val === "string" && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}/.test(val)) {
        types.add("date");
      } else {
        types.add(typeof val);
      }
    }
  }

  return Array.from(fieldMap.entries()).map(([name, typesSet]) => ({
    name,
    types: Array.from(typesSet),
  }));
}

/**
 * Connect read-only to a MongoDB Atlas URI, inspect non-system databases and collections,
 * compute exact row counts, capture static top-10 sample records, and fetch up to maxDocsPerCollection docs.
 */
export async function fetchAtlasData(uri, maxDocsPerCollection = 2000, clientFactory = null) {
  if (!uri || typeof uri !== "string" || !/^mongodb(\+srv)?:\/\//i.test(uri.trim())) {
    throw new Error("Invalid MongoDB URI. Must start with mongodb:// or mongodb+srv://");
  }

  const trimmedUri = uri.trim();
  const client = clientFactory
    ? clientFactory(trimmedUri)
    : new MongoClient(trimmedUri, {
        serverSelectionTimeoutMS: 8000,
        connectTimeoutMS: 8000,
      });

  try {
    await client.connect();

    const explicitDb = parseDatabaseFromUri(trimmedUri);
    let targetDatabases = [];

    if (explicitDb && !SYSTEM_DATABASES.has(explicitDb)) {
      targetDatabases = [explicitDb];
    } else {
      try {
        const listRes = await client.db("admin").admin().listDatabases();
        targetDatabases = (listRes.databases || [])
          .map((d) => d.name)
          .filter((name) => name && !SYSTEM_DATABASES.has(name));
      } catch {
        // Fallback if the user credentials lack cluster-wide listDatabases permission
        const fallbackDb = client.db().databaseName;
        if (fallbackDb && !SYSTEM_DATABASES.has(fallbackDb)) {
          targetDatabases = [fallbackDb];
        }
      }
    }

    const databasesSummary = [];
    const allDocuments = [];
    const topRecords = [];
    let totalCollections = 0;
    let totalDocuments = 0;
    let fetchedDocuments = 0;

    for (const dbName of targetDatabases) {
      const db = client.db(dbName);
      const rawCollections = await db.listCollections().toArray();
      const nonSystemCols = rawCollections
        .map((c) => c.name)
        .filter((name) => name && !name.startsWith("system."));

      const collectionsSummary = [];

      for (const colName of nonSystemCols) {
        totalCollections += 1;
        const collection = db.collection(colName);
        const rowCount = await collection.countDocuments({});
        totalDocuments += rowCount;

        const rawDocs = await collection.find({}).limit(maxDocsPerCollection).toArray();
        const serializedDocs = rawDocs.map(serializeBsonValue);
        fetchedDocuments += serializedDocs.length;

        const fields = inferFieldTypes(serializedDocs);
        const sampleRecords = serializedDocs.slice(0, 10);

        for (const doc of serializedDocs) {
          allDocuments.push({
            database: dbName,
            collection: colName,
            document: doc,
          });
        }

        if (topRecords.length < 10) {
          for (const rec of sampleRecords) {
            if (topRecords.length >= 10) break;
            topRecords.push({
              _database: dbName,
              _collection: colName,
              ...rec,
            });
          }
        }

        collectionsSummary.push({
          name: colName,
          rowCount,
          fetchedCount: serializedDocs.length,
          fields,
          sampleRecords,
        });
      }

      if (collectionsSummary.length > 0 || explicitDb === dbName) {
        databasesSummary.push({
          name: dbName,
          collections: collectionsSummary,
        });
      }
    }

    if (databasesSummary.length === 0 || totalCollections === 0) {
      throw new Error(
        "Connected successfully, but no non-system databases or collections were found for this URI."
      );
    }

    const staticSummary = {
      databaseCount: databasesSummary.length,
      totalCollections,
      totalDocuments,
      fetchedDocuments,
      databases: databasesSummary,
      topRecords,
    };

    return {
      databases: databasesSummary.map((d) => d.name),
      documents: allDocuments,
      staticSummary,
    };
  } finally {
    await client.close().catch(() => {});
  }
}
