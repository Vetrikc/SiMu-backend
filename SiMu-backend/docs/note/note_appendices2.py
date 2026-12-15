# -*- coding: utf-8 -*-
import note_style as s


def appendices_extra(doc):
    s.h1(doc, "Приложение К. Интеграционный тест пагинации")
    s.p(doc, "Тест поднимает PostgreSQL и Redis через Testcontainers, загружает данные и "
              "проверяет, что вторая страница продолжает первую без пропусков и дублей.")
    s.code(doc, """
@Tag("integration")
@SpringBootTest
@ActiveProfiles("test")
@Testcontainers
class MusicPaginationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    @ServiceConnection
    static GenericContainer<?> redis =
            new GenericContainer<>("redis:7-alpine").withExposedPorts(6379);

    @Autowired MusicService service;
    @Autowired MusicRepository repository;

    @Test
    void secondPageContinuesFirstWithoutGaps() {
        for (long i = 1; i <= 5; i++) {
            repository.save(music(i));
        }
        PageResponse<MusicDTO> first = service.getPage(null, 2);
        PageResponse<MusicDTO> second = service.getPage(first.nextCursor(), 2);

        assertThat(first.items()).extracting(MusicDTO::id).containsExactly(1L, 2L);
        assertThat(second.items()).extracting(MusicDTO::id).containsExactly(3L, 4L);
        assertThat(second.hasMore()).isTrue();
        assertThat(second.nextCursor()).isEqualTo(4L);
    }
}
""")
