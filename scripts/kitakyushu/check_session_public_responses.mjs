// Run against a loopback Web instance populated with synthetic fixtures.
// node check_session_public_responses.mjs PORT SLUG PUBLIC_SESSION_MARKER PUBLIC_CARD_MARKER PRIVATE_FIELD_MARKER DRAFT_MARKER SAMPLE_MARKER
import assert from "node:assert/strict";
import { isDeepStrictEqual } from "node:util";

const [port, slug, sessionMarker, cardMarker, ...forbidden] =
	process.argv.slice(2);
assert(/^\d+$/.test(port) && Number(port) > 0 && Number(port) <= 65535);
assert(/^[a-z0-9-]+$/.test(slug ?? ""));
assert(
	forbidden.length >= 3,
	"Provide private-field, draft and sample fixture markers",
);
const markers = [sessionMarker, cardMarker, ...forbidden];
assert(markers.every((value) => /^[A-Za-z0-9_-]{6,}$/.test(value ?? "")));
assert.equal(new Set(markers).size, markers.length);

function checkForbidden(text) {
	for (const marker of forbidden) {
		assert(!text.includes(marker), "Unexpected fixture marker");
	}
}

function expectedTree(path) {
	let tree = ["__PAGE__", {}];
	const segments = path === "/" ? [] : ["kokkai", ["slug", slug, "d"], "bills"];
	for (const segment of ["(main)", ...segments].reverse()) {
		tree = [segment, { children: tree }];
	}
	return ["", { children: tree }, "$undefined", "$undefined", true];
}

// Next 15.5 production output for these two pages uses text model rows,
// module references, resource hints and redirects in unused notFound slots.
function parseFlight(text) {
	const rows = new Map();
	const redirects = [];
	const lines = text.trimEnd().split("\n");
	for (const line of lines) {
		const match = /^([0-9a-f]*):(HL|HC|I|E)?(.+)$/.exec(line);
		assert(match, "Malformed Flight row");
		const [, id, tag, json] = match;
		const value = JSON.parse(json);
		checkForbidden(JSON.stringify(value));
		if (tag === "HL" || tag === "HC") {
			assert(!id && Array.isArray(value), "Invalid resource hint");
			continue;
		}
		assert(id && !rows.has(id), "Missing or duplicate Flight row ID");
		if (tag === "E") {
			assert(value.digest === "NEXT_REDIRECT;replace;/;307;", "Flight error");
			redirects.push(id);
		}
		if (tag === "I") assert(Array.isArray(value), "Invalid module row");
		rows.set(id, { tag, value });
	}
	const root = rows.get("0");
	assert(
		root && !root.tag && root.value?.f?.length === 1,
		"Missing Flight root",
	);
	const model = root.value;
	assert(typeof model.b === "string" && model.b.trim(), "Missing build ID");
	assert(
		Array.isArray(model.f) && Array.isArray(model.f[0]),
		"Invalid Flight data",
	);
	const patch = model.f[0];
	assert(patch.length >= 4 && patch.length % 2 === 0, "Incomplete route patch");
	for (const id of redirects) {
		assert(
			JSON.stringify(patch.at(-3))?.includes(`"notFound":["$L${id}",`),
			"Unexpected redirect",
		);
	}
	return { rows, model, lines };
}

function checkFlight(text, path, mode, positive, build) {
	checkForbidden(text);
	const { rows, model, lines } = parseFlight(text);
	// A browser navigation can omit shared layouts and send a subtree patch.
	const patch = model.f[0];
	const prefix = patch.slice(0, -4);
	const [tree, seed, head, partial] = patch.slice(-4);
	let expected = expectedTree(path);
	for (let i = 0; i < prefix.length; i += 2) {
		expected = expected[1].children;
		assert(
			expected &&
				prefix[i] === "children" &&
				isDeepStrictEqual(prefix[i + 1], expected[0]),
			"Unexpected segment path",
		);
	}
	assert(isDeepStrictEqual(tree, expected), "Unexpected route");
	if (build) assert(model.b === build, "Different build");

	// Only the exact, single-row, bodyless prefetch may omit the page marker.
	if (mode === "prefetch" && seed === null) {
		const routeOnly = {
			b: build,
			f: [[...prefix, tree, null, [null, null], true]],
			S: false,
		};
		assert(
			lines.length === 1 && isDeepStrictEqual(model, routeOnly),
			"Unexpected prefetch data",
		);
		return "route-only";
	}

	// Check the page payload itself. A marker in metadata alone is insufficient.
	assert(
		Array.isArray(head) && typeof partial === "boolean",
		"Incomplete page patch",
	);
	let node = seed;
	for (let route = tree; route; route = route[1].children) {
		assert(
			Array.isArray(node) &&
				node.length === 5 &&
				isDeepStrictEqual(node[0], route[0]),
			"Missing route data",
		);
		if (route[0] === "__PAGE__") break;
		node = node[2]?.children;
	}
	const page = node[1]?.[3]?.children?.[0];
	const reference = typeof page === "string" && /^\$L?([a-f0-9]+)$/.exec(page);
	const payload = reference ? rows.get(reference[1]) : { value: page };
	assert(
		payload && !payload.tag && Array.isArray(payload.value),
		"Missing page payload",
	);
	assert(
		JSON.stringify(payload.value).includes(positive),
		"Missing public page marker",
	);
	for (const { tag, value } of rows.values()) {
		if (tag) continue;
		for (const ref of JSON.stringify(value).matchAll(
			/"\$(?:L|@)?([a-f0-9]+)(?::[^"]*)?"/g,
		)) {
			assert(rows.has(ref[1]), "Unresolved Flight reference");
		}
	}
	return model.b;
}

function checkHtml(text, path, positive, build) {
	const body = /<body\b[^>]*>([\s\S]*?)<\/body>/i.exec(text)?.[1];
	assert(body, "Missing HTML body");
	const visible = body
		.replace(/<(script|style)\b[^>]*>[\s\S]*?<\/\1>/gi, "")
		.replace(/<!--[^]*?-->|<[^>]*>/g, "");
	checkForbidden(visible);
	assert(visible.includes(positive), "Missing public HTML marker");
	const chunks = [];
	for (const match of body.matchAll(
		/self\.__next_f\.push\((\[1,.*?\])\)<\/script>/gs,
	)) {
		const chunk = JSON.parse(match[1]);
		assert(
			chunk[0] === 1 && chunk.length === 2 && typeof chunk[1] === "string",
			"Invalid embedded chunk",
		);
		chunks.push(chunk[1]);
	}
	assert(
		chunks.length &&
			chunks.length === body.split("self.__next_f.push(").length - 1,
		"Missing or malformed embedded Flight",
	);
	return checkFlight(chunks.join(""), path, "html", positive, build);
}

let build;
for (const [path, positive] of [
	["/", sessionMarker],
	[`/kokkai/${slug}/bills`, cardMarker],
]) {
	for (const mode of ["html", "flight", "prefetch"]) {
		try {
			const headers = new Headers();
			if (mode !== "html") headers.set("RSC", "1");
			if (mode === "prefetch") headers.set("Next-Router-Prefetch", "1");
			const response = await fetch(`http://127.0.0.1:${port}${path}`, {
				headers,
				redirect: "error",
				signal: AbortSignal.timeout(15000),
			});
			const text = new TextDecoder("utf-8", { fatal: true }).decode(
				await response.arrayBuffer(),
			);
			checkForbidden(text);
			assert.equal(response.status, 200);
			const mime = response.headers
				.get("content-type")
				?.split(";")[0]
				.trim()
				.toLowerCase();
			assert(
				mime === (mode === "html" ? "text/html" : "text/x-component"),
				"Wrong content type",
			);
			assert(text.trim(), "Empty response");
			const result =
				mode === "html"
					? checkHtml(text, path, positive, build)
					: checkFlight(text, path, mode, positive, build);
			build ??= result;
			console.log(
				"PASS",
				path,
				mode,
				result === "route-only" ? "route-only" : "page",
			);
		} catch (error) {
			// Never print raw response data, JSON parse excerpts or fixture values.
			const reason =
				error.code === "ERR_ASSERTION" ? error.message : error.name;
			console.error("FAIL", path, mode, reason);
			process.exit(1);
		}
	}
}
