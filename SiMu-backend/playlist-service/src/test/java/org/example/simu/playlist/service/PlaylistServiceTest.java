package org.example.simu.playlist.service;

import org.example.simu.playlist.client.MusicServiceClient;
import org.example.simu.playlist.entity.PlayList;
import org.example.simu.playlist.exception.PlaylistNotFoundException;
import org.example.simu.playlist.mapper.PlaylistMapper;
import org.example.simu.playlist.repository.PlayListRepository;
import org.example.simu.playlist.repository.UserPlaylistRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PlaylistServiceTest {

    @Mock
    private PlayListRepository playListRepository;

    @Mock
    private UserPlaylistRepository userPlaylistRepository;

    @Mock
    private PlaylistMapper playlistMapper;

    @Mock
    private MusicServiceClient musicServiceClient;

    @InjectMocks
    private PlaylistService service;

    @Test
    void strangerCannotReadPlaylist() {
        when(userPlaylistRepository.existsByUserIdAndPlaylistId(2L, 10L)).thenReturn(false);

        assertThatThrownBy(() -> service.getPlaylist(10L, 2L))
                .isInstanceOf(PlaylistNotFoundException.class);
        verifyNoInteractions(playListRepository);
    }

    @Test
    void ownerGetsEmptyWhenPlaylistDisappeared() {
        when(userPlaylistRepository.existsByUserIdAndPlaylistId(1L, 10L)).thenReturn(true);
        when(playListRepository.findById(10L)).thenReturn(Optional.empty());

        assertThat(service.getPlaylist(10L, 1L)).isEmpty();
    }
}