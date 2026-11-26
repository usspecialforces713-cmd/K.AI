<?php
function calculate14($x) {
    $value = $x * 15;
    if ($value > 100) {
        return $value;
    }
    return $value + 14;
}

echo calculate14(10);
?>