"""
Retrieval Blocks — RAG, KAG, FlowRAG, HybridSearch.
All heavy libraries are lazy-imported inside methods.
"""
import logging
from typing import Dict, Any, List, Optional
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry

log = logging.getLogger(__name__)


# ============================================================================
# RAGBlock — Retrieval-Augmented Generation
# ============================================================================

@BlockRegistry.register
class RAGBlock(Block):
    """Retrieval-Augmented Generation — embed query, retrieve chunks, return context."""

    def _get_collection(self):
        import chromadb
        persist_dir = self.config.get("persist_directory", "./chroma_db")
        collection_name = self.config.get("collection_name", "rag_context")
        client = chromadb.PersistentClient(path=persist_dir)
        return client.get_or_create_collection(collection_name)

    def _embed(self, text: str) -> List[float]:
        from sentence_transformers import SentenceTransformer
        model_name = self.config.get("model_name", "all-MiniLM-L6-v2")
        if not hasattr(self, "_st_model") or self._st_model is None:
            self._st_model = SentenceTransformer(model_name)
        return self._st_model.encode(text).tolist()

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        action = inputs.get("action", "query")
        try:
            if action == "store":
                return self._store(inputs)
            elif action == "query":
                return self._query(inputs)
            else:
                return BlockResult(success=False, data={}, error=f"Unknown action: {action}")
        except Exception as e:
            log.error(f"RAGBlock error: {e}")
            return BlockResult(success=False, data={}, error=str(e))

    def _store(self, inputs: Dict[str, Any]) -> BlockResult:
        collection = self._get_collection()
        documents = inputs.get("documents", [])
        if isinstance(documents, str):
            documents = [documents]
        metadatas = inputs.get("metadatas", [{} for _ in documents])
        embeddings = [self._embed(d) for d in documents]
        import hashlib
        provided_ids = inputs.get("ids")
        default_ids = [hashlib.md5(d.encode()).hexdigest()[:16] for d in documents]
        if isinstance(provided_ids, list) and len(provided_ids) >= len(documents):
            ids = provided_ids[:len(documents)]
        else:
            ids = default_ids
        collection.add(documents=documents, embeddings=embeddings, metadatas=metadatas, ids=ids)
        return BlockResult(success=True, data={"stored": len(documents)})

    def _query(self, inputs: Dict[str, Any]) -> BlockResult:
        query = inputs.get("query", inputs.get("message", ""))
        top_k = inputs.get("top_k", self.config.get("top_k", 5))
        collection = self._get_collection()
        query_embedding = self._embed(query)
        results = collection.query(query_embeddings=[query_embedding], n_results=top_k)
        chunks = results["documents"][0] if results["documents"] else []
        distances = results["distances"][0] if results["distances"] else []
        metadatas = results["metadatas"][0] if results["metadatas"] else []
        context = "\n\n---\n\n".join(chunks)
        return BlockResult(
            success=True,
            data={
                "context": context,
                "chunks": chunks,
                "distances": distances,
                "sources": metadatas,
                "ready_for_llm": True,
                "query": query,
            },
            metadata={"chunks_retrieved": len(chunks)},
        )

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="RAGBlock",
            category="retrieval",
            description="Retrieval-Augmented Generation using ChromaDB + SentenceTransformers",
            input_ports=["query", "documents", "action"],
            output_ports=["context", "chunks", "sources"],
            config_schema={
                "collection_name": {"type": "string", "default": "rag_context"},
                "persist_directory": {"type": "string", "default": "./chroma_db"},
                "top_k": {"type": "integer", "default": 5},
                "model_name": {"type": "string", "default": "all-MiniLM-L6-v2"},
            },
            icon="📚",
            color="#6366F1",
            port_types={"query": "text", "documents": "dict", "action": "text", "context": "text", "chunks": "dict", "sources": "dict"},
        )


# ============================================================================
# KAGBlock — Knowledge-Augmented Generation (graph)
# ============================================================================

@BlockRegistry.register
class KAGBlock(Block):
    """Knowledge-Augmented Generation using an in-memory NetworkX knowledge graph."""

    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self._graph = None

    def _get_graph(self):
        if self._graph is None:
            import networkx as nx
            self._graph = nx.MultiDiGraph()
        return self._graph

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        action = inputs.get("action", "query_entity")
        g = self._get_graph()
        try:
            if action == "add_triple":
                subj = inputs.get("subject", "")
                pred = inputs.get("predicate", "")
                obj  = inputs.get("object", "")
                if not (subj and pred and obj):
                    return BlockResult(success=False, data={}, error="add_triple requires subject, predicate, object")
                g.add_edge(subj, obj, relation=pred)
                return BlockResult(success=True, data={"added": f"({subj})-[{pred}]->({obj})", "node_count": g.number_of_nodes()})

            elif action == "query_entity":
                entity = inputs.get("entity", "")
                if entity not in g:
                    return BlockResult(success=True, data={"triples": [], "entity": entity})
                triples = []
                for _, obj, data in g.out_edges(entity, data=True):
                    triples.append({"subject": entity, "predicate": data.get("relation", "related_to"), "object": obj})
                for subj, _, data in g.in_edges(entity, data=True):
                    triples.append({"subject": subj, "predicate": data.get("relation", "related_to"), "object": entity})
                context = ". ".join(f"{t['subject']} {t['predicate']} {t['object']}" for t in triples)
                return BlockResult(success=True, data={"triples": triples, "context": context, "entity": entity})

            elif action == "query_relation":
                predicate = inputs.get("predicate", "")
                pairs = [(u, v) for u, v, d in g.edges(data=True) if d.get("relation") == predicate]
                context = ". ".join(f"{s} {predicate} {o}" for s, o in pairs)
                return BlockResult(success=True, data={"pairs": pairs, "context": context, "predicate": predicate})

            elif action == "get_neighbors":
                import networkx as nx
                entity = inputs.get("entity", "")
                max_hops = inputs.get("max_hops", self.config.get("max_hops", 2))
                max_neighbors = self.config.get("max_neighbors", 50)
                if entity not in g:
                    return BlockResult(success=True, data={"neighbors": []})
                subgraph_nodes = list(nx.ego_graph(g, entity, radius=max_hops).nodes())[:max_neighbors]
                neighbors = []
                for n in subgraph_nodes:
                    if n != entity:
                        edges = []
                        for u, v, d in g.out_edges(entity, data=True):
                            if v == n:
                                edges.append({"predicate": d.get("relation"), "direction": "out"})
                        for u, v, d in g.in_edges(entity, data=True):
                            if u == n:
                                edges.append({"predicate": d.get("relation"), "direction": "in"})
                        neighbors.append({"node": n, "edges": edges})
                return BlockResult(success=True, data={"entity": entity, "neighbors": neighbors})

            elif action == "export_context":
                entity = inputs.get("entity", "")
                lines = []
                for u, v, d in g.edges(data=True):
                    if not entity or entity in (u, v):
                        lines.append(f"{u} --[{d.get('relation','?')}]--> {v}")
                return BlockResult(success=True, data={"context": "\n".join(lines), "triple_count": len(lines)})

            elif action == "stats":
                return BlockResult(success=True, data={"nodes": g.number_of_nodes(), "edges": g.number_of_edges()})

            else:
                return BlockResult(success=False, data={}, error=f"Unknown action: {action}")

        except Exception as e:
            log.error(f"KAGBlock error: {e}")
            return BlockResult(success=False, data={}, error=str(e))

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="KAGBlock",
            category="retrieval",
            description="Knowledge-Augmented Generation using in-memory NetworkX knowledge graph",
            input_ports=["action", "subject", "predicate", "object", "entity"],
            output_ports=["context", "triples", "neighbors"],
            config_schema={
                "max_hops": {"type": "integer", "default": 2},
                "max_neighbors": {"type": "integer", "default": 50},
            },
            icon="🕸️",
            color="#F59E0B",
            port_types={"action": "text", "subject": "text", "predicate": "text", "object": "text", "entity": "text", "context": "text", "triples": "dict", "neighbors": "dict"},
        )


# ============================================================================
# FlowRAGBlock — Multi-step retrieval with decomposition + re-ranking
# ============================================================================

@BlockRegistry.register
class FlowRAGBlock(Block):
    """FlowRAG — decompose query → multi-step retrieval → re-rank → unified context."""

    def _get_collection(self, name: Optional[str] = None):
        import chromadb
        persist_dir = self.config.get("persist_directory", "./chroma_db")
        collection_name = name or self.config.get("collection_name", "rag_context")
        client = chromadb.PersistentClient(path=persist_dir)
        return client.get_or_create_collection(collection_name)

    def _embed(self, texts: List[str]):
        from sentence_transformers import SentenceTransformer
        if not hasattr(self, "_model") or self._model is None:
            self._model = SentenceTransformer(self.config.get("model_name", "all-MiniLM-L6-v2"))
        return self._model.encode(texts)

    def _decompose(self, query: str) -> List[str]:
        import re
        # Split on conjunctions and question words
        parts = re.split(r"\b(and also|and then|also|additionally|furthermore|plus|as well as)\b", query, flags=re.I)
        parts = [p.strip() for p in parts if p.strip() and len(p.strip()) > 8 and not p.strip().lower() in
                 {"and also","and then","also","additionally","furthermore","plus","as well as"}]
        if not parts:
            # Split long query into halves
            words = query.split()
            mid = len(words) // 2
            parts = [" ".join(words[:mid]), " ".join(words[mid:])] if mid > 3 else [query]
        # Always include original
        if query not in parts:
            parts.insert(0, query)
        return parts[:self.config.get("steps", 3)]

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        import numpy as np
        query = inputs.get("complex_query", inputs.get("query", inputs.get("message", "")))
        collection_name = inputs.get("collection_name", self.config.get("collection_name", "rag_context"))
        top_k_per_step = self.config.get("top_k_per_step", 5)
        final_top_k = inputs.get("top_k", self.config.get("final_top_k", 8))

        try:
            collection = self._get_collection(collection_name)
            sub_queries = self._decompose(query)
            all_chunks: Dict[str, Dict] = {}  # id → {doc, score, sub_query}
            trace = []

            for sq in sub_queries:
                sq_emb = self._embed([sq])[0]
                results = collection.query(query_embeddings=[sq_emb.tolist()], n_results=top_k_per_step)
                docs = results["documents"][0] if results["documents"] else []
                dists = results["distances"][0] if results["distances"] else []
                ids = results["ids"][0] if results["ids"] else []
                for doc, dist, did in zip(docs, dists, ids):
                    if did not in all_chunks or dist < all_chunks[did]["distance"]:
                        all_chunks[did] = {"doc": doc, "distance": dist, "sub_query": sq}
                trace.append({"sub_query": sq, "chunks_found": len(docs)})

            # Re-rank by cosine similarity to original query
            if all_chunks:
                orig_emb = self._embed([query])[0]
                chunk_texts = [v["doc"] for v in all_chunks.values()]
                chunk_embs = self._embed(chunk_texts)
                cosine_scores = (chunk_embs @ orig_emb) / (
                    np.linalg.norm(chunk_embs, axis=1) * np.linalg.norm(orig_emb) + 1e-9
                )
                ranked = sorted(zip(all_chunks.values(), cosine_scores.tolist()),
                                key=lambda x: x[1], reverse=True)[:final_top_k]
                top_chunks = [r[0]["doc"] for r in ranked]
                top_scores = [r[1] for r in ranked]
            else:
                top_chunks, top_scores = [], []

            context = "\n\n---\n\n".join(top_chunks)
            return BlockResult(
                success=True,
                data={
                    "context": context,
                    "chunks": top_chunks,
                    "scores": top_scores,
                    "sub_queries": sub_queries,
                    "retrieval_trace": trace,
                    "total_candidates": len(all_chunks),
                    "ready_for_llm": True,
                },
                metadata={"sub_queries": len(sub_queries), "final_chunks": len(top_chunks)},
            )
        except Exception as e:
            log.error(f"FlowRAGBlock error: {e}")
            return BlockResult(success=False, data={}, error=str(e))

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="FlowRAGBlock",
            category="retrieval",
            description="Multi-step retrieval with query decomposition and cosine re-ranking",
            input_ports=["complex_query", "collection_name", "top_k"],
            output_ports=["context", "chunks", "retrieval_trace"],
            config_schema={
                "collection_name": {"type": "string", "default": "rag_context"},
                "persist_directory": {"type": "string", "default": "./chroma_db"},
                "steps": {"type": "integer", "default": 3},
                "top_k_per_step": {"type": "integer", "default": 5},
                "final_top_k": {"type": "integer", "default": 8},
                "model_name": {"type": "string", "default": "all-MiniLM-L6-v2"},
            },
            icon="🌊",
            color="#06B6D4",
            port_types={"complex_query": "text", "collection_name": "text", "top_k": "any", "context": "text", "chunks": "dict", "retrieval_trace": "dict"},
        )


# ============================================================================
# HybridSearchBlock — BM25 + Vector fusion
# ============================================================================

@BlockRegistry.register
class HybridSearchBlock(Block):
    """Hybrid retrieval: BM25 keyword search + vector similarity, then weighted fusion."""

    def _embed(self, texts: List[str]):
        from sentence_transformers import SentenceTransformer
        if not hasattr(self, "_model") or self._model is None:
            self._model = SentenceTransformer(self.config.get("model_name", "all-MiniLM-L6-v2"))
        return self._model.encode(texts)

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        import numpy as np
        query = inputs.get("query", inputs.get("message", ""))
        documents = inputs.get("documents_list", inputs.get("documents", []))
        top_k = inputs.get("top_k", self.config.get("top_k", 10))
        alpha = self.config.get("alpha", 0.7)  # vector weight

        if not documents:
            return BlockResult(success=False, data={}, error="No documents provided in 'documents_list'")

        try:
            from rank_bm25 import BM25Okapi
        except ImportError:
            return BlockResult(success=False, data={}, error="rank_bm25 not installed: pip install rank-bm25")

        try:
            # BM25 scores
            tokenized = [d.lower().split() for d in documents]
            bm25 = BM25Okapi(tokenized)
            bm25_scores = np.array(bm25.get_scores(query.lower().split()))
            bm25_norm = (bm25_scores - bm25_scores.min()) / (bm25_scores.max() - bm25_scores.min() + 1e-9)

            # Vector scores
            all_texts = [query] + documents
            embeddings = self._embed(all_texts)
            q_emb = embeddings[0]
            doc_embs = embeddings[1:]
            cosine = (doc_embs @ q_emb) / (np.linalg.norm(doc_embs, axis=1) * np.linalg.norm(q_emb) + 1e-9)
            cosine_norm = (cosine - cosine.min()) / (cosine.max() - cosine.min() + 1e-9)

            # Fusion
            fused = alpha * cosine_norm + (1 - alpha) * bm25_norm
            top_indices = np.argsort(fused)[::-1][:top_k]

            results = [
                {
                    "document": documents[i],
                    "fused_score": float(fused[i]),
                    "vector_score": float(cosine_norm[i]),
                    "bm25_score": float(bm25_norm[i]),
                    "index": int(i),
                }
                for i in top_indices
            ]
            context = "\n\n---\n\n".join(r["document"] for r in results)

            return BlockResult(
                success=True,
                data={
                    "results": results,
                    "context": context,
                    "query": query,
                    "alpha": alpha,
                    "ready_for_llm": True,
                },
                metadata={"docs_scored": len(documents), "top_k": top_k},
            )
        except Exception as e:
            log.error(f"HybridSearchBlock error: {e}")
            return BlockResult(success=False, data={}, error=str(e))

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="HybridSearchBlock",
            category="retrieval",
            description="Fused BM25 + vector search — best of keyword and semantic retrieval",
            input_ports=["query", "documents_list", "top_k"],
            output_ports=["results", "context"],
            config_schema={
                "alpha": {"type": "number", "default": 0.7, "description": "Vector weight (0=BM25 only, 1=vector only)"},
                "top_k": {"type": "integer", "default": 10},
                "model_name": {"type": "string", "default": "all-MiniLM-L6-v2"},
            },
            icon="🔀",
            color="#8B5CF6",
            port_types={"query": "text", "documents_list": "dict", "top_k": "any", "results": "dict", "context": "text"},
        )
