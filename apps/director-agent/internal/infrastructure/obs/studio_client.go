package obs

import (
	"context"
	"encoding/json"
	"fmt"
)

func (c *Client) listScenes(ctx context.Context) ([]string, error) {
	raw, err := c.request(ctx, "GetSceneList", nil)
	if err != nil {
		return nil, err
	}
	var out struct {
		Scenes []struct {
			SceneName string `json:"sceneName"`
		} `json:"scenes"`
	}
	if err := json.Unmarshal(raw, &out); err != nil {
		return nil, err
	}
	names := make([]string, 0, len(out.Scenes))
	for _, scene := range out.Scenes {
		if scene.SceneName != "" {
			names = append(names, scene.SceneName)
		}
	}
	return names, nil
}

func (c *Client) createScene(ctx context.Context, name string) error {
	_, err := c.request(ctx, "CreateScene", map[string]any{"sceneName": name})
	return err
}

func (c *Client) listSceneItems(ctx context.Context, scene string) ([]sceneItem, error) {
	raw, err := c.request(ctx, "GetSceneItemList", map[string]any{"sceneName": scene})
	if err != nil {
		return nil, err
	}
	var out struct {
		SceneItems []struct {
			ID      int    `json:"sceneItemId"`
			Source  string `json:"sourceName"`
			Enabled bool   `json:"sceneItemEnabled"`
			Index   int    `json:"sceneItemIndex"`
		} `json:"sceneItems"`
	}
	if err := json.Unmarshal(raw, &out); err != nil {
		return nil, err
	}
	items := make([]sceneItem, 0, len(out.SceneItems))
	for _, item := range out.SceneItems {
		items = append(items, sceneItem{
			ID: item.ID, Source: item.Source, Enabled: item.Enabled, Index: item.Index,
		})
	}
	return items, nil
}

func (c *Client) inputExists(ctx context.Context, name string) (bool, error) {
	raw, err := c.request(ctx, "GetInputList", nil)
	if err != nil {
		return false, err
	}
	var out struct {
		Inputs []struct {
			InputName string `json:"inputName"`
		} `json:"inputs"`
	}
	if err := json.Unmarshal(raw, &out); err != nil {
		return false, err
	}
	for _, input := range out.Inputs {
		if input.InputName == name {
			return true, nil
		}
	}
	return false, nil
}

func (c *Client) getInputSettings(ctx context.Context, name string) (map[string]any, error) {
	raw, err := c.request(ctx, "GetInputSettings", map[string]any{"inputName": name})
	if err != nil {
		return nil, err
	}
	var out struct {
		InputSettings map[string]any `json:"inputSettings"`
	}
	if err := json.Unmarshal(raw, &out); err != nil {
		return nil, err
	}
	if out.InputSettings == nil {
		return map[string]any{}, nil
	}
	return out.InputSettings, nil
}

func (c *Client) createInput(ctx context.Context, scene, name, kind string, settings map[string]any, enabled bool) error {
	_, err := c.request(ctx, "CreateInput", map[string]any{
		"sceneName":        scene,
		"inputName":        name,
		"inputKind":        kind,
		"inputSettings":    settings,
		"sceneItemEnabled": enabled,
	})
	if err != nil {
		return fmt.Errorf("%s: %w", name, err)
	}
	return nil
}

func (c *Client) setInputSettings(ctx context.Context, name string, settings map[string]any) error {
	_, err := c.request(ctx, "SetInputSettings", map[string]any{
		"inputName":     name,
		"inputSettings": settings,
		"overlay":       true,
	})
	return err
}

func (c *Client) createSceneItem(ctx context.Context, scene, source string, enabled bool) error {
	_, err := c.request(ctx, "CreateSceneItem", map[string]any{
		"sceneName":        scene,
		"sourceName":       source,
		"sceneItemEnabled": enabled,
	})
	return err
}

func (c *Client) removeSceneItem(ctx context.Context, scene string, itemID int) error {
	_, err := c.request(ctx, "RemoveSceneItem", map[string]any{
		"sceneName":   scene,
		"sceneItemId": itemID,
	})
	return err
}

func (c *Client) setSceneItemEnabled(ctx context.Context, scene string, itemID int, enabled bool) error {
	_, err := c.request(ctx, "SetSceneItemEnabled", map[string]any{
		"sceneName":        scene,
		"sceneItemId":      itemID,
		"sceneItemEnabled": enabled,
	})
	return err
}

func (c *Client) setSceneItemIndex(ctx context.Context, scene string, itemID, index int) error {
	_, err := c.request(ctx, "SetSceneItemIndex", map[string]any{
		"sceneName":      scene,
		"sceneItemId":    itemID,
		"sceneItemIndex": index,
	})
	return err
}

func (c *Client) setSceneItemTransform(ctx context.Context, scene string, itemID int, transform map[string]any) error {
	_, err := c.request(ctx, "SetSceneItemTransform", map[string]any{
		"sceneName":          scene,
		"sceneItemId":        itemID,
		"sceneItemTransform": transform,
	})
	return err
}
