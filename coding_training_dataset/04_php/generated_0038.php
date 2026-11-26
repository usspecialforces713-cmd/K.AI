<?php
function calculate38($x) {
    $value = $x * 39;
    if ($value > 100) {
        return $value;
    }
    return $value + 38;
}

echo calculate38(10);
?>