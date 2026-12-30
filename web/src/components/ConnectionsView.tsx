import { ArrowRight } from "lucide-react";
import { useMemo, useState } from "react";
import { formatOrder, getRelationLabel } from "../lib/format";
import { lessonPath } from "../lib/router";
import type {
    ConnectionRelation,
    LessonConnection,
    LessonPayload,
} from "../types/course";

interface ConnectionsViewProps {
    courseId: string;
    connections: LessonConnection[];
    lessonsMap: Map<string, LessonPayload>;
}

export function ConnectionsView({
    courseId,
    connections,
    lessonsMap,
}: ConnectionsViewProps) {
    const [relationFilter, setRelationFilter] = useState<
        "all" | ConnectionRelation
    >("all");

    const filtered = useMemo(() => {
        if (relationFilter === "all") return connections;
        return connections.filter((conn) => conn.relation === relationFilter);
    }, [connections, relationFilter]);

    return (
        <div className="content-stack">
            <header className="page-hero">
                <h1>Concept Connections</h1>
                <p className="page-hero__sub">
                    Prerequisites, extensions, and exam-relevant contrasts
                    connecting lessons in this course.
                </p>
            </header>

            <div className="filter-pills">
                {(
                    [
                        "all",
                        "prerequisite",
                        "extends",
                        "contrasts_with",
                    ] as const
                ).map((rel) => (
                    <button
                        key={rel}
                        type="button"
                        className={`pill-btn ${relationFilter === rel ? "pill-btn--active" : ""}`}
                        onClick={() => setRelationFilter(rel)}
                    >
                        {rel === "all"
                            ? `All (${connections.length})`
                            : getRelationLabel(rel)}
                    </button>
                ))}
            </div>

            {filtered.length === 0 ? (
                <div className="card empty-inline">
                    No connections found for this filter.
                </div>
            ) : (
                <div className="connection-list">
                    {filtered.map((conn, idx) => {
                        const fromLesson = lessonsMap.get(conn.from_lesson_id);
                        const toLesson = lessonsMap.get(conn.to_lesson_id);
                        if (!fromLesson || !toLesson) return null;

                        return (
                            <article
                                key={`${conn.from_lesson_id}-${conn.to_lesson_id}-${conn.relation}-${idx}`}
                                className="card connection-map-card"
                            >
                                <div className="connection-map-card__head">
                                    <span
                                        className={`badge badge--rel-${conn.relation}`}
                                    >
                                        {getRelationLabel(conn.relation)}
                                    </span>
                                </div>
                                <div className="connection-map-card__pair">
                                    <a
                                        href={lessonPath(
                                            courseId,
                                            fromLesson.id,
                                        )}
                                        className="lesson-chip lesson-chip--lg"
                                    >
                                        {formatOrder(fromLesson.order)} ·{" "}
                                        {fromLesson.title}
                                    </a>
                                    <ArrowRight
                                        size={16}
                                        className="connection-arrow"
                                        aria-hidden="true"
                                    />
                                    <a
                                        href={lessonPath(courseId, toLesson.id)}
                                        className="lesson-chip lesson-chip--lg"
                                    >
                                        {formatOrder(toLesson.order)} ·{" "}
                                        {toLesson.title}
                                    </a>
                                </div>
                                <p className="connection-map-card__note">
                                    {conn.note}
                                </p>
                            </article>
                        );
                    })}
                </div>
            )}
        </div>
    );
}
