<?php
function calculate61($x) {
    $value = $x * 62;
    if ($value > 100) {
        return $value;
    }
    return $value + 61;
}

echo calculate61(10);
?>