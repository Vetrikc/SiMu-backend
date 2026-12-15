package org.example.simu.music.service;

import org.example.simu.music.dto.MusicDTO;
import org.example.simu.music.dto.PageResponse;
import org.example.simu.music.entity.Music;
import org.example.simu.music.exception.MusicNotFoundException;
import org.example.simu.music.mapper.MusicMapper;
import org.example.simu.music.repository.MusicRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.SliceImpl;

import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class MusicServiceTest {

    @Mock
    private MusicRepository repository;

    @Mock
    private MusicMapper mapper;

    @InjectMocks
    private MusicService service;

    @Test
    void returnsPageWithCursorWhenMoreRowsExist() {
        Music first = music(1L);
        Music second = music(2L);
        when(repository.findPage(eq(null), any(PageRequest.class)))
                .thenReturn(new SliceImpl<>(List.of(first, second), PageRequest.of(0, 2), true));
        when(mapper.toDto(any(Music.class)))
                .thenAnswer(inv -> new MusicDTO(((Music) inv.getArgument(0)).getId(), "n", "a", "u"));

        PageResponse<MusicDTO> page = service.getPage(null, 2);

        assertThat(page.items()).hasSize(2);
        assertThat(page.hasMore()).isTrue();
        assertThat(page.nextCursor()).isEqualTo(2L);
    }

    @Test
    void deleteUnknownTrackFailsWithNotFound() {
        when(repository.findById(404L)).thenReturn(Optional.empty());

        assertThatThrownBy(() -> service.deleteMusic(404L))
                .isInstanceOf(MusicNotFoundException.class);
    }

    private Music music(Long id) {
        Music music = new Music();
        music.setId(id);
        music.setName("n");
        music.setArtist("a");
        music.setUrl("u");
        return music;
    }
}
